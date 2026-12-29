import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { Artwork, RandomChoice } from "@/lib/api";
import AddedCard from "@/features/adding/AddedCard";
import type { AddedPicture } from "@/features/adding/savingApi";
import type { StartAdding } from "@/features/adding/useFilePicker";
import ArtworkLabel from "@/features/detail/ArtworkLabel";
import DetailHanging from "@/features/detail/DetailHanging";
import { isCompleteArtwork, type CompleteArtwork } from "@/lib/completeArtwork";
import { DetailNavigation } from "@/features/detail/DetailNavigation";
import CardFoot from "@/components/CardFoot";
import DetailPage from "./DetailPage";
import EditActions from "@/features/edit/EditActions";
import EditPanels from "./EditPanels";
import { forgetDraft } from "@/features/edit/drafts/drafts";
import FavoriteButton from "@/features/detail/FavoriteButton";
import FavoriteProblem from "@/features/detail/FavoriteProblem";
import OriginalProblem from "@/features/detail/OriginalProblem";
import { wallPath } from "@/lib/navigation/routing";
import StartSending from "@/features/sending/StartSending";
import SendPanel, { SendLedge } from "@/features/sending/SendPanel";
import { moveForLookup, moveForSending } from "@/features/detail/editMove";
import { useArtwork } from "@/features/detail/useArtwork";
import { useBehindSettings } from "@/features/detail/useBehindSettings";
import { useDetailMoves } from "@/features/detail/useDetailMoves";
import { useEditMove } from "@/features/detail/useEditMove";
import { useEditing } from "@/features/edit/useEditing";
import { useFavorite } from "@/features/detail/useFavorite";
import { useLookup } from "@/features/lookup/useLookup";
import { useOriginal } from "@/features/detail/useOriginal";
import { useMessages } from "@/hooks/useMessages";
import { reasonOf } from "@/lib/requestErrors";
import { messages } from "./language/messages";
import { sharedMessages } from "@/lib/language/messages";
import { usePanelFocus } from "@/hooks/usePanelFocus";
import { forDetail, usePreload } from "@/features/random-work/usePreload";
import type { RandomWork } from "@/features/random-work/useRandomWork";
import { useSending } from "@/features/sending/useSending";
import type { Frames } from "@/hooks/useFrames";
import { framesShowing } from "@/lib/frameWords";
import { useSwipe } from "@/features/detail/useSwipe";
import { ErrorNotice, WallWords } from "@/components/WallMessage";
import { titleWords } from "@/features/edit/found/searchWords";
import CuratorNotes from "@/features/curating/CuratorNotes";
import { useCurating } from "@/features/curating/useCurating";
import { useTranslating } from "@/features/curating/useTranslating";
import type { SectionId } from "@/lib/wallGroups";
import { loadProblemText } from "@/lib/wallProblems";
import { placeLabel } from "@/lib/wallPlaces";
import type { FilterState, WallState } from "@/lib/wallState";

interface ArtworkDetailProps {
  artworkId: string;
  /** The section it was opened in, where it can hang in several. */
  section: SectionId | undefined;
  /** The artwork came after another one, and not from the wall or an address. */
  moved: boolean;
  /** What is known about it when it was chosen at random. */
  chosen: RandomChoice | null;
  /** The user just added it, and did not go on from here yet. */
  added: AddedPicture | null;
  addPicture: StartAdding;
  random: RandomWork;
  state: WallState;
  filters: FilterState;
  /** The form with its details is open. */
  editingOpen: boolean;
  onEditingChange: (open: boolean) => void;
  /** It has gone from the catalog while the form is open. */
  missing: boolean;
  onEdited: (artwork: CompleteArtwork) => void;
  /** The Curator curates it now, so that it stays open as after an edit. */
  onCurating: () => void;
  /** Its file was changed, which gave it another Artwork ID. */
  onFollow: (artworkId: string) => void;
  onMove: (artworkId: string, position: number) => void;
  onShow: (start: number, end: number) => void;
  onReload: () => void;
  onClose: () => void;
  onFavoriteChange: (artwork: Artwork) => void;
  /** Show everything that matches one filter. */
  onOpenWall: (chosen: Partial<FilterState>) => void;
  frames: Frames;
  /** Go to the Frames in Settings, and then come back here. */
  onSetUpFrames: () => void;
  /** Settings is open over the page. */
  covered: boolean;
  sourcesHref: string;
  onOpenSources: () => void;
}

/** One artwork on the wall, between the ones before and after it. */
export default function ArtworkDetail({
  artworkId,
  section,
  moved,
  chosen,
  added,
  addPicture,
  random,
  state,
  filters,
  editingOpen,
  onEditingChange,
  missing,
  onEdited,
  onCurating,
  onFollow,
  onMove,
  onShow,
  onReload,
  onClose,
  onFavoriteChange,
  onOpenWall,
  frames,
  onSetUpFrames,
  covered,
  sourcesHref,
  onOpenSources,
}: ArtworkDetailProps) {
  const words = useMessages(messages).artwork;
  const sharedWords = useMessages(sharedMessages);
  const mainRef = useRef<HTMLElement>(null);
  // A text that comes with the page, as after a trip along the wall, is not announced.
  const [settled, setSettled] = useState(false);
  useEffect(() => setSettled(true), []);
  const sending = useSending({
    artworkId,
    frames,
    editing: editingOpen,
    move: (open, change) => {
      // Nobody would see it move behind Settings.
      if (covered) {
        change();
      } else {
        moveForSending(open, change);
      }
    },
  });
  const {
    position,
    gap,
    hungBeside,
    neighbors,
    isFirst,
    isLast,
    waitingFor,
    move,
    swipe,
  } = useDetailMoves({
      artworkId,
      section,
      moved,
      chosen,
      state,
      sending: sending.open,
      editing: editingOpen,
      covered,
      mainRef,
      onMove,
      onShow,
    });
  useLayoutEffect(() => {
    if (added) {
      // What had the focus is gone.
      mainRef.current?.focus({ preventScroll: true });
    }
    // Only as the page opens.
  }, []);
  const { artwork, error, replace } = useArtwork(
    artworkId,
    added?.artwork ?? hungBeside(0) ?? chosen?.artwork,
    state.snapshot,
  );
  const changeEditing = useEditMove({
    artworkId,
    editing: editingOpen,
    covered,
    onEditingChange,
  });
  const editing = useEditing({
    artworkId,
    artwork,
    snapshot: state.snapshot,
    open: editingOpen,
    missing,
    onOpenChange: changeEditing,
    onSaved: (saved) => {
      replace(saved);
      onEdited(saved);
    },
    onFollow,
  });
  const { form } = editing;
  const lookup = useLookup(editingOpen, covered, moveForLookup);
  // As after saving its details, a curated work stays open with its neighbors.
  const curating = useCurating(artworkId, (curated) => {
    replace(curated);
    onEdited(curated);
  });
  const translating = useTranslating(artworkId, replace);
  const curateAgain = () => {
    onCurating();
    curating.start();
  };
  const rememberPlace = useBehindSettings(covered);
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
  usePreload(forDetail(neighbors.next, neighbors.previous, hungBeside(2)));
  // Anywhere on the wall, which on a touch screen is mostly not the artwork.
  const swipeHandlers = useSwipe((direction) =>
    swipe(direction === "left" ? "next" : "previous"),
  );

  const note = sending.open
    ? null
    : (editing.savedMessage ?? sending.sentMessage ?? sending.failedMessage);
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
  const setUpFrames = () => {
    rememberPlace();
    onSetUpFrames();
  };
  const several = frames.frames.length > 1;
  const editActions = form && (
    <EditActions
      formId={formId}
      form={form}
      onBack={lookup.open && !lookup.beside ? lookup.close : null}
    />
  );

  const page = {
    wallHref: wallPath(filters),
    onClose: form ? () => form.guard.requestInstead(onClose) : onClose,
    editing: form !== null,
    saving: form?.saving,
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
            title={words.notLoaded}
            text={reasonOf(error, sharedWords)}
          />
        ) : (
          <WallWords
            heading="h1"
            role="status"
            title={words.loading}
            delayed
          />
        )}
      </DetailPage>
    );
  }

  const positionText = placeLabel(
    state,
    position,
    gap,
    section,
    sharedWords,
  );
  const announcement = words.announced(
    shown.title,
    shown.artist,
    positionText,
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
            waitingFor={waitingFor}
            onMove={form ? null : move}
          />
        )
      }
      ledgeActions={
        <>
          <FavoriteButton favorite={favorite} compact />
          <FavoriteProblem favorite={favorite} />
          <StartSending
            ref={sendFocus.ledgeButtonRef}
            artworkId={artworkId}
            frames={frames}
            onPress={startSending}
            onChosen={sending.forgetSent}
            compact
          />
        </>
      }
      ledgeTask={
        sending.open && <SendLedge sending={sending} onSetUp={setUpFrames} />
      }
      formLedge={!lookup.beside && editActions}
      notice={
        state.loadProblem && (
          <ErrorNotice
            className="detail-notice"
            error={loadProblemText(state.loadProblem, sharedWords)}
            retry={{ label: sharedWords.tryAgain, run: onReload }}
          />
        )
      }
    >
      <p role="status" className="sr-only">
        {settled && moved && !form && announcement}
      </p>
      <DetailHanging
        artwork={shown}
        original={original}
        moved={moved}
        screen={sending.screen}
        onFrame={framesShowing(frames.frames, shown.id, sharedWords)}
        neighbors={form ? {} : neighbors}
        filters={filters}
        onMove={move}
      />
      <div className={form ? "detail-side steady-fields" : "detail-side"}>
        <OriginalProblem original={original} mainRef={mainRef} />
        {form ? (
          <EditPanels
            formId={formId}
            form={form}
            stops={editing.stops}
            formRef={editFocus.panelRef}
            lookup={lookup}
            foot={lookup.beside && <CardFoot>{editActions}</CardFoot>}
            sourcesHref={sourcesHref}
            onOpenSources={() => {
              rememberPlace();
              onOpenSources();
            }}
          />
        ) : sending.open ? (
          <SendPanel
            ref={sendFocus.panelRef}
            sending={sending}
            onSetUp={setUpFrames}
          />
        ) : (
          <ArtworkLabel
            key={shown.id}
            artwork={shown}
            onOpenWall={onOpenWall}
            onEdit={sending.pending ? null : editing.start}
            onDeleted={() => {
              if (isCompleteArtwork(shown)) {
                forgetDraft(shown);
              }
              onReload();
              // closePage uses wallReturn's zoomOut, also used when leaving adding.
              onClose();
            }}
            editButtonRef={editFocus.sideButtonRef}
            curatorNotes={
              <CuratorNotes
                artwork={shown}
                curating={{ ...curating, start: curateAgain }}
                translating={translating}
                onLookItUp={
                  sending.pending || !editing.start
                    ? null
                    : () => {
                        editing.start?.();
                        lookup.showConsidered(shown.id, titleWords(shown));
                      }
                }
              />
            }
          />
        )}
        {/* Always there, so that a new text in it is announced. */}
        <p ref={noteRef} role="status" className="detail-sent">
          {form ? null : note}
        </p>
        {!sending.open && !form && (
          <div className="detail-actions">
            <StartSending
              ref={sendFocus.sideButtonRef}
              artworkId={artworkId}
              frames={frames}
              onPress={startSending}
              onChosen={sending.forgetSent}
            />
            <FavoriteButton
              favorite={favorite}
              className="label-card"
              compact={several}
            />
            <FavoriteProblem favorite={favorite} />
          </div>
        )}
        {added && !sending.open && !form && (
          <AddedCard added={added} start={addPicture} />
        )}
      </div>
    </DetailPage>
  );
}
