import { useMemo, useRef, type MouseEvent, type RefObject } from "react";
import FilterDrawer from "@/features/filters/components/FilterDrawer";
import type { RandomTrip } from "@/lib/navigation/navigationView";
import type { WallAnchor } from "@/lib/navigation/wallAnchor";
import type { Rows } from "@/lib/hangGroups";
import HangingWall from "@/features/wall/components/HangingWall";
import type { GroupingChoice } from "@/features/wall/components/GroupChoice";
import { RandomNotice } from "@/features/random-work/RandomWork";
import { isPlainLeftClick, type PageLink } from "@/lib/navigation/routing";
import DropWords from "@/features/adding/dropping/DropWords";
import SeveralNotice from "@/features/adding/dropping/SeveralNotice";
import { useFileDrop } from "@/features/adding/dropping/useFileDrop";
import {
  useFilePicker,
  type StartAdding,
} from "@/features/adding/useFilePicker";
import CuratingChip from "@/features/curator/CuratingChip";
import CurateAgainPanel, {
  type CurateScope,
} from "@/features/curator/CurateAgainPanel";
import { useQueue } from "@/features/curator/useQueue";
import { useStoredModel } from "@/features/curator/useStoredModel";
import { glideToNewPlaces } from "@/features/wall/lib/newPlacesMotion";
import { useFilterOptions } from "@/hooks/useFilterOptions";
import { useKeyboardSpace } from "@/hooks/useKeyboardSpace";
import { settling } from "@/lib/motion";
import type { Frames } from "@/hooks/useFrames";
import type { Lights } from "@/features/wall/hooks/useLights";
import { useArrivalPreload } from "@/features/random-work/useArrivalPreload";
import type { RandomWork } from "@/features/random-work/useRandomWork";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { useLingering } from "@/hooks/useLingering";
import { useRehang, type KeepArtUp } from "@/features/wall/hooks/useRehang";
import { useWallGlide, type WallGlide } from "@/features/wall/hooks/useWallGlide";
import { useWallFonts } from "@/features/wall/hooks/useWallFonts";
import { useWallHome } from "@/features/wall/hooks/useWallHome";
import { useWallScroll } from "@/features/wall/hooks/useWallScroll";
import Menu from "./Menu";
import { useWallDrawer } from "./useWallDrawer";
import WallLedge from "./WallLedge";
import OnFrameLink from "@/features/wall/components/OnFrameLink";
import {
  EmptyWallMessage,
  PassingNotice,
  ScanWords,
  WallNotice,
} from "@/components/WallMessage";
import { sizeInPlace } from "@/lib/thumbnailSize";
import type { Grouping } from "@/lib/wallGroups";
import { wallSections, type WallSection } from "@/lib/wallSections";
import {
  initialFilters,
  isFiltered,
  isScanning,
  type ChangeFilters,
  type FilterState,
  type WallState,
} from "@/lib/wallState";
import { messages } from "./language/messages";
import type { ClosedNote } from "./useDetailCheck";

const DRAWER_ID = "filter-drawer";

interface ArtworkWallProps {
  state: WallState;
  filters: FilterState;
  chosenRows: Rows | null;
  onRowsChange: (rows: Rows) => void;
  lights: Lights;
  grouping: GroupingChoice;
  random: RandomWork;
  frames: Frames;
  anchorRef: RefObject<WallAnchor | null>;
  /** An artwork to bring onto the screen when the wall comes back, if it is not. */
  revealRef: RefObject<number | null>;
  /** Glides the wall along to a random work. */
  glideRef: RefObject<WallGlide | null>;
  /** The wall glides to a random work, and nothing on it can be used meanwhile. */
  trip: RandomTrip | null;
  /** Keeps the art up before the page above has the wall hang something else. */
  keepArtUpRef: RefObject<KeepArtUp | null>;
  /** That comes soon, and nothing on the wall can be used until then. */
  rearranging: boolean;
  onAnchor: () => void;
  /** Why the detail page closed by itself, for a while after it did. */
  closedNote: ClosedNote | null;
  onClosedNoteRead: () => void;
  /** Whether the filter drawer is open. */
  finding: boolean;
  onOpenFilters: (covering: boolean) => void;
  onCloseFilters: () => void;
  onOpenDetail: (artworkId: string, position?: number) => void;
  /** What the open panel asks to curate again; null while it is closed. */
  curatingAgain: CurateScope | null;
  onCuratingAgainChange: (scope: CurateScope | null) => void;
  /** The Curator's page, which the menu leads to. */
  curatorLink: PageLink;
  /** The way back to the first-time setup, until it is finished. */
  finishLink: PageLink | null;
  settingsLink: PageLink;
  /** What "Add a picture" leads to. */
  addPicture: StartAdding;
  onDropPicture: (file: File) => void;
  onShow: (start: number, end: number) => void;
  onFiltersChange: ChangeFilters;
  onSavedSearchesChange: () => void;
  onRescan: () => void;
  onReload: () => void;
}

export default function ArtworkWall({
  state,
  filters,
  chosenRows,
  onRowsChange,
  lights,
  grouping,
  random,
  frames,
  anchorRef,
  revealRef,
  glideRef,
  trip,
  keepArtUpRef,
  rearranging,
  onAnchor,
  closedNote,
  onClosedNoteRead,
  finding,
  onOpenFilters,
  onCloseFilters,
  onOpenDetail,
  curatingAgain,
  onCuratingAgainChange: setCuratingAgain,
  curatorLink,
  finishLink,
  settingsLink,
  addPicture,
  onDropPicture,
  onShow,
  onFiltersChange,
  onSavedSearchesChange,
  onRescan,
  onReload,
}: ArtworkWallProps) {
  const { total, sections: loadedSections } = state;
  const travelling = trip !== null || rearranging;
  const fontsReady = useWallFonts();
  const pageRef = useRef<HTMLDivElement>(null);
  const queue = useQueue();
  const { model } = useStoredModel();
  const filtered = isFiltered(filters);
  const picker = useFilePicker(addPicture);
  const drop = useFileDrop(travelling ? null : onDropPicture);
  const drawer = useWallDrawer({
    pageRef,
    open: finding,
    hasWords: filters.query.trim() !== "",
    onOpen: onOpenFilters,
    onClose: onCloseFilters,
  });
  // A click beside the pictures on the wall above the drawer closes the drawer.
  const closeFromWall = (event: MouseEvent) => {
    // An artwork opens as ever, and the wall's own buttons work.
    const control = (event.target as Element).closest("a[href], button, input");
    if (!control && isPlainLeftClick(event)) {
      drawer.close();
    }
  };
  const loadedOptions = useFilterOptions(drawer.open, state.snapshot);
  const keyboardSpace = useKeyboardSpace(drawer.open, pageRef);
  const { closed, wall } = useMessages(messages);
  const sharedWords = useMessages(sharedMessages);
  // Memoized, because hanging thousands of sections again takes a while.
  const sections = useMemo((): WallSection[] => {
    if (!fontsReady || total === 0 || !loadedSections) {
      return [];
    }
    const { sections: hung, group: hungBy } = loadedSections;
    return wallSections(hung, { filters, group: hungBy }, sharedWords);
  }, [fontsReady, filters, total, loadedSections, sharedWords]);
  const scroll = useWallScroll(
    sections,
    chosenRows,
    drawer.besideWall,
    state.anchorMoves,
    anchorRef,
    revealRef,
    onAnchor,
  );
  const { passing, plasterShift } = useWallGlide(scroll, glideRef);
  const { goingHome, goHome } = useWallHome(scroll, glideRef);
  const { hang, scroller } = scroll;
  useArrivalPreload(trip, state, (artwork, position) =>
    hang && position < hang.count
      ? sizeInPlace(artwork, hang.placeOf(position), hang.frameWidth)
      : "small",
  );
  const { layerRef, begin, standing } = useRehang(
    scroller,
    state.loading,
    keepArtUpRef,
  );
  const changeFilters: ChangeFilters = (next, typing) => {
    // Nobody would see it behind the drawer.
    if (!drawer.covering) {
      begin();
    }
    onFiltersChange(next, typing);
  };
  const chooseGroup = (group: Grouping) => {
    begin();
    grouping.choose(group);
  };
  // While the next art loads, an empty wall keeps what it says. Otherwise the words would
  // go and come back with every letter of a search that matches nothing.
  const emptyRef = useRef<{ state: WallState; filters: FilterState } | null>(null);
  if (!state.loading) {
    emptyRef.current = total === 0 ? { state, filters } : null;
  }
  const empty =
    standing && state.loading
      ? emptyRef.current
      : total === 0
        ? { state, filters }
        : null;
  // Its words fade out as the art comes. Those about loading go at once, because they
  // may not have come up yet.
  const wordsRef = useRef<HTMLDivElement>(null);
  const saidRef = useRef(empty);
  if (empty) {
    saidRef.current = empty.state.loading ? null : empty;
  }
  const wordsGoing = useLingering(empty !== null, wordsRef);
  const words = empty ?? (wordsGoing ? saidRef.current : null);
  // Then the words on the empty wall are about that already.
  const unloaded = state.disconnected || state.loadProblem !== null;

  const stepTo = (rows: Rows) => {
    glideToNewPlaces(pageRef.current, settling("--duration-lift"), () => {
      scroll.holdMiddle();
      onRowsChange(rows);
    });
  };

  return (
    <div
      ref={pageRef}
      className="wall-surface flex h-dvh flex-col overflow-clip"
      inert={travelling}
    >
      {picker.input}
      {/* Before the wall in the page, so the keyboard reaches its controls without
          passing every artwork. Only its look puts it below. */}
      <header
        ref={drawer.headerRef}
        className="wall-controls"
        style={keyboardSpace}
      >
        <WallLedge
          state={state}
          filters={filters}
          scroll={scroll}
          random={random}
          fontsReady={fontsReady}
          drawerId={DRAWER_ID}
          drawer={drawer}
          menu={
            <Menu
              // A trip that starts in the menu closes it.
              key={travelling ? "travelling" : "resting"}
              state={state}
              filtered={filtered}
              onHome={
                scroll.rows || scroll.showsLogo || !hang ? null : goHome
              }
              onAddPicture={scroll.rows ? null : picker.open}
              random={scroll.rows ? null : random}
              grouping={{ ...grouping, choose: chooseGroup }}
              lights={lights}
              model={model}
              queue={queue}
              curatorLink={curatorLink}
              finishLink={finishLink}
              settingsLink={settingsLink}
              onCurateAgain={setCuratingAgain}
              onRescan={onRescan}
            />
          }
          curating={<CuratingChip status={queue.status} link={curatorLink} />}
          onFrame={
            frames.favorite?.shows && (
              <OnFrameLink
                name={frames.favorite.name}
                artwork={frames.favorite.shows}
                filters={filters}
                onOpen={onOpenDetail}
              />
            )
          }
          onFiltersChange={changeFilters}
          onHome={goHome}
          onStep={stepTo}
          onAddPicture={picker.open}
        />
        {curatingAgain && (
          <CurateAgainPanel
            filters={curatingAgain === "wall" ? filters : initialFilters}
            filtered={curatingAgain === "wall" && filtered}
            onClose={() => setCuratingAgain(null)}
            onAdded={() => {
              setCuratingAgain(null);
              curatorLink.onOpen();
            }}
          />
        )}
        {(drawer.open || drawer.closing) && (
          <FilterDrawer
            ref={drawer.drawerRef}
            id={DRAWER_ID}
            filters={filters}
            loaded={loadedOptions}
            closing={drawer.closing}
            view={drawer.view}
            sheet={drawer.sheet}
            narrow={drawer.narrow}
            snapshot={state.snapshot}
            onFiltersChange={changeFilters}
            onSavedSearchesChange={onSavedSearchesChange}
            onViewChange={drawer.changeView}
            onWordsUsed={drawer.focusStart}
            onOpenDetail={onOpenDetail}
            onClose={drawer.close}
            onCurate={
              model?.connected
                ? () => {
                    drawer.close();
                    setCuratingAgain("wall");
                  }
                : undefined
            }
          />
        )}
      </header>
      <main className="relative min-h-0 flex-1" inert={drawer.covering || goingHome}>
        <h1 className="sr-only">Artwall</h1>
        <p id="scan-status" role="status" className="sr-only">
          <ScanWords step={state.scanStep} />
        </p>
        <section
          ref={scroll.setWall}
          id="wall"
          className={`absolute inset-0 ${drawer.besideWall ? "wall-beside-drawer" : ""}`}
          onClick={drawer.besideWall ? closeFromWall : undefined}
          aria-label={wall}
          aria-busy={state.loading || isScanning(state)}
        >
          {hang && (
            <HangingWall
              batches={state.batches}
              filters={filters}
              hang={hang}
              scroll={scroll}
              passing={passing}
              plasterShift={plasterShift}
              frames={frames.frames}
              arriving={standing}
              onOpenDetail={onOpenDetail}
              onShow={onShow}
            />
          )}
          {words && (
            <div
              ref={wordsRef}
              className="goes-as-art-comes"
              data-going={wordsGoing || undefined}
              inert={wordsGoing}
            >
              <EmptyWallMessage
                {...words}
                onAddPicture={picker.open}
                onRescan={onRescan}
                onReload={onReload}
                onClearFilters={() => changeFilters(initialFilters)}
              />
            </div>
          )}
        </section>
        <div ref={layerRef} className="wall-stand-ins" aria-hidden="true" />
        <DropWords over={drop.over} />
        {drop.several > 0 ? (
          <SeveralNotice {...drop} />
        ) : closedNote ? (
          <PassingNotice text={closed[closedNote]} onPassed={onClosedNoteRead} />
        ) : random.problem && !random.reason ? (
          <RandomNotice random={random} className="wall-notice" />
        ) : (
          (state.total > 0 || (isFiltered(filters) && !unloaded)) && (
            <WallNotice state={state} onRescan={onRescan} onReload={onReload} />
          )
        )}
      </main>
    </div>
  );
}
