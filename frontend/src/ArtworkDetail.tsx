import { useId, useLayoutEffect, useRef } from "react";
import type { Artwork, RandomChoice } from "./api";
import ArtworkLabel from "./ArtworkLabel";
import DetailHanging from "./DetailHanging";
import type { CompleteArtwork } from "./completeArtwork";
import { DetailNavigation } from "./DetailNavigation";
import DetailPage from "./DetailPage";
import EditLedge from "./EditLedge";
import EditPanels from "./EditPanels";
import FavoriteButton from "./FavoriteButton";
import OriginalProblem from "./OriginalProblem";
import { wallPath } from "./routing";
import { StartSendButton } from "./SendButton";
import SendPanel, { SendLedge } from "./SendPanel";
import { useArtwork } from "./useArtwork";
import { useBehindSources } from "./useBehindSources";
import { useDetailMoves } from "./useDetailMoves";
import { useEditing } from "./useEditing";
import { useFavorite } from "./useFavorite";
import { useLookup } from "./useLookup";
import { useOriginal } from "./useOriginal";
import { usePanelFocus } from "./usePanelFocus";
import { usePreload } from "./usePreload";
import type { RandomWork } from "./useRandomWork";
import { useSending } from "./useSending";
import { useSwipe } from "./useSwipe";
import { ErrorNotice, WallWords } from "./WallMessage";
import { positionLabel, type FilterState, type WallState } from "./wallState";

interface ArtworkDetailProps {
  artworkId: string;
  /** The artwork came after another one, and not from the wall or an address. */
  moved: boolean;
  /** What is known about it when it was chosen at random. */
  chosen: RandomChoice | null;
  random: RandomWork;
  state: WallState;
  filters: FilterState;
  /** The form with its details is open. */
  editingOpen: boolean;
  onEditingChange: (open: boolean) => void;
  /** It has gone from the catalog while the form is open. */
  missing: boolean;
  onEdited: (artwork: CompleteArtwork) => void;
  /** Its file was renamed or changed, which gave it another Artwork ID. */
  onFollow: (artworkId: string) => void;
  onMove: (artworkId: string) => void;
  onShow: (start: number, end: number) => void;
  onReload: () => void;
  onClose: () => void;
  onFavoriteChange: (artwork: Artwork) => void;
  /** Show everything that matches one filter. */
  onOpenWall: (chosen: Partial<FilterState>) => void;
  /** The metadata sources are open over the form. */
  covered: boolean;
  sourcesHref: string;
  onOpenSources: (artworkId: string) => void;
}

/** One artwork on the wall, between the ones before and after it. */
export default function ArtworkDetail({
  artworkId,
  moved,
  chosen,
  random,
  state,
  filters,
  editingOpen,
  onEditingChange,
  missing,
  onEdited,
  onFollow,
  onMove,
  onShow,
  onReload,
  onClose,
  onFavoriteChange,
  onOpenWall,
  covered,
  sourcesHref,
  onOpenSources,
}: ArtworkDetailProps) {
  const mainRef = useRef<HTMLElement>(null);
  const sending = useSending(artworkId);
  const { position, hungBeside, neighbors, isFirst, isLast, move, swipe } =
    useDetailMoves({
      artworkId,
      moved,
      chosen,
      state,
      sending: sending.open,
      editing: editingOpen,
      mainRef,
      onMove,
      onShow,
    });
  const { artwork, error, replace } = useArtwork(
    artworkId,
    hungBeside(0) ?? chosen?.artwork,
    state.snapshot,
  );
  const editing = useEditing({
    artworkId,
    artwork,
    snapshot: state.snapshot,
    open: editingOpen,
    missing,
    onOpenChange: onEditingChange,
    onSaved: (saved) => {
      replace(saved);
      onEdited(saved);
    },
    onFollow,
  });
  const { form } = editing;
  const lookup = useLookup(editingOpen, covered);
  const rememberPlace = useBehindSources(covered);
  // The one in the form stays there, whatever becomes of it in the catalog.
  const shown = artwork ?? form?.original ?? null;
  const original = useOriginal(shown, moved);
  const favorite = useFavorite(artwork, (updated) => {
    replace(updated);
    onFavoriteChange(updated);
  });
  const sendFocus = usePanelFocus(sending.open, { subject: artworkId });
  const editFocus = usePanelFocus(editingOpen, { startAtTop: true });
  const formId = useId();
  usePreload([neighbors.next, neighbors.previous, hungBeside(2)]);
  // Anywhere on the wall, which on a touch screen is mostly not the artwork.
  const swipeHandlers = useSwipe((direction) =>
    swipe(direction === "left" ? "next" : "previous"),
  );

  const note = sending.open
    ? null
    : (editing.savedMessage ?? sending.sentMessage ?? sending.sendError);
  const noteRef = useRef<HTMLParagraphElement>(null);
  useLayoutEffect(() => {
    if (note) {
      noteRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [note]);
  const startSending = () => {
    editing.forgetSaved();
    sending.start();
  };

  const page = {
    wallHref: wallPath(filters),
    onClose,
    onEscape: form
      ? lookup.open
        ? lookup.close
        : form.guard.requestLeave
      : sending.open && !error
        ? sending.cancel
        : undefined,
    mainRef,
    random,
    covered,
    swipe: swipeHandlers,
  };
  if (!shown || (error && !form)) {
    return (
      <DetailPage {...page}>
        {error ? (
          <WallWords
            heading="h1"
            role="alert"
            title="The artwork details could not be loaded"
            text={error}
          />
        ) : (
          <WallWords
            heading="h1"
            role="status"
            title="Loading artwork…"
            delayed
          />
        )}
      </DetailPage>
    );
  }

  const positionText =
    position === null ? null : positionLabel(position, state.total);
  const announcement = [
    shown.title,
    shown.artist ?? "artist unknown",
    ...(positionText ? [positionText] : []),
  ].join(", ");
  const favoriteError = favorite.error && (
    <p role="alert" className="detail-notice label-card">
      {favorite.error}
    </p>
  );
  return (
    <DetailPage
      {...page}
      navigation={
        positionText && (
          <DetailNavigation
            positionText={positionText}
            isFirst={isFirst}
            isLast={isLast}
            onMove={move}
          />
        )
      }
      ledgeActions={
        <>
          <FavoriteButton favorite={favorite} compact />
          {favoriteError}
          <StartSendButton
            ref={sendFocus.ledgeButtonRef}
            onPress={startSending}
            compact
          />
        </>
      }
      ledgeTask={sending.open && <SendLedge sending={sending} />}
      formLedge={
        form && (
          <EditLedge
            formId={formId}
            form={form}
            onBack={lookup.open && !lookup.beside ? lookup.close : null}
          />
        )
      }
      notice={
        state.loadError && (
          <ErrorNotice
            className="detail-notice"
            error={state.loadError}
            retry={{ label: "Try again", run: onReload }}
          />
        )
      }
    >
      <p role="status" className="sr-only">
        {moved && !form && announcement}
      </p>
      <DetailHanging
        artwork={shown}
        original={original}
        moved={moved}
        screen={sending.screen}
        neighbors={form ? {} : neighbors}
        filters={filters}
        onMove={move}
      />
      <div className="detail-side">
        <OriginalProblem original={original} mainRef={mainRef} />
        {form ? (
          <EditPanels
            formId={formId}
            form={form}
            stops={editing.stops}
            formRef={editFocus.panelRef}
            lookup={lookup}
            sourcesHref={sourcesHref}
            onOpenSources={() => {
              rememberPlace();
              onOpenSources(artworkId);
            }}
          />
        ) : sending.open ? (
          <SendPanel ref={sendFocus.panelRef} sending={sending} />
        ) : (
          <ArtworkLabel
            key={shown.id}
            artwork={shown}
            onOpenWall={onOpenWall}
            onEdit={sending.pending ? null : editing.start}
            editButtonRef={editFocus.sideButtonRef}
          />
        )}
        {/* Always there, so that a new text in it is announced. */}
        <p ref={noteRef} role="status" className="detail-sent">
          {form ? null : note}
        </p>
        {!sending.open && !form && (
          <div className="detail-actions">
            <StartSendButton
              ref={sendFocus.sideButtonRef}
              onPress={startSending}
            />
            <FavoriteButton favorite={favorite} className="label-card" />
            {favoriteError}
          </div>
        )}
      </div>
    </DetailPage>
  );
}
