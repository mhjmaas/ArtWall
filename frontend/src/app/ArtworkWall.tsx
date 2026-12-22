import { useMemo, useRef, type MouseEvent, type RefObject } from "react";
import CatalogStatus from "@/features/wall/components/CatalogStatus";
import FilterDrawer from "@/features/filters/components/FilterDrawer";
import type { WallAnchor } from "@/lib/navigation/wallAnchor";
import type { Rows } from "@/lib/hangGroups";
import HangingWall from "@/features/wall/components/HangingWall";
import GroupChoice, {
  type GroupingChoice,
} from "@/features/wall/components/GroupChoice";
import LightsChoice from "@/features/wall/components/LightsChoice";
import { RandomMenuSection, RandomNotice } from "@/features/random-work/RandomWork";
import { isPlainLeftClick, type PageLink } from "@/lib/navigation/routing";
import CuratorMenuSection from "@/features/curator/CuratorMenuSection";
import CuratingChip from "@/features/curator/CuratingChip";
import CurateAgainPanel from "@/features/curator/CurateAgainPanel";
import { useQueue } from "@/features/curator/useQueue";
import { useStoredModel } from "@/features/curator/useStoredModel";
import SetupLinks, {
  type SetupLink,
} from "@/features/wall/components/SetupLinks";
import { animateStep } from "@/features/wall/lib/stepMotion";
import { useFilterDrawer } from "@/features/filters/hooks/useFilterDrawer";
import { useFilterOptions } from "@/hooks/useFilterOptions";
import { useKeyboardSpace } from "@/hooks/useKeyboardSpace";
import type { Frames } from "@/hooks/useFrames";
import type { Lights } from "@/features/wall/hooks/useLights";
import type { RandomWork } from "@/features/random-work/useRandomWork";
import { useWallFonts } from "@/features/wall/hooks/useWallFonts";
import { useWallScroll } from "@/features/wall/hooks/useWallScroll";
import WallLedge from "./WallLedge";
import OnFrameLink from "@/features/wall/components/OnFrameLink";
import WallMenu from "@/features/wall/components/WallMenu";
import { EmptyWallMessage, PassingNotice, WallNotice } from "@/components/WallMessage";
import { wallSections, type WallSection } from "@/lib/wallSections";
import {
  initialFilters,
  isFiltered,
  isScanning,
  worksLabel,
  type FilterState,
  type WallState,
} from "@/lib/wallState";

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
  onAnchor: () => void;
  /** Why the detail page closed by itself, for a while after it did. */
  closedNote: string | null;
  onClosedNoteRead: () => void;
  /** Whether the filter drawer is open. */
  finding: boolean;
  onOpenFilters: (covering: boolean) => void;
  onCloseFilters: () => void;
  onOpenDetail: (artworkId: string, position?: number) => void;
  /** Whether the panel is open that asks what the Curator is to curate again. */
  curatingAgain: boolean;
  onCuratingAgainChange: (open: boolean) => void;
  /** The Curator's page, which the menu leads to. */
  curatorLink: PageLink;
  /** The pages with settings that the menu leads to. */
  setupLinks: SetupLink[];
  onShow: (start: number, end: number) => void;
  onFiltersChange: (filters: FilterState) => void;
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
  setupLinks,
  onShow,
  onFiltersChange,
  onSavedSearchesChange,
  onRescan,
  onReload,
}: ArtworkWallProps) {
  const { total, works, sections: loadedSections } = state;
  const fontsReady = useWallFonts();
  const pageRef = useRef<HTMLDivElement>(null);
  const queue = useQueue();
  const { model } = useStoredModel();
  const filtered = isFiltered(filters);
  const drawer = useFilterDrawer({
    open: finding,
    hasWords: filters.query.trim() !== "",
    onOpen: onOpenFilters,
    onClose: onCloseFilters,
  });
  const covered = drawer.open && drawer.sheet;
  // Then the wall shows above the drawer, and a click beside the pictures on it
  // closes the drawer.
  const besideDrawer = drawer.open && !drawer.sheet;
  const closeFromWall = (event: MouseEvent) => {
    // An artwork opens as ever, and the wall's own buttons work.
    const control = (event.target as Element).closest("a[href], button, input");
    if (!control && isPlainLeftClick(event)) {
      drawer.close();
    }
  };
  const loadedOptions = useFilterOptions(drawer.open, state.snapshot);
  const keyboardSpace = useKeyboardSpace(drawer.open, pageRef);
  // Memoized, because hanging thousands of sections again takes a while.
  const sections = useMemo((): WallSection[] => {
    if (!fontsReady || total === 0 || !loadedSections) {
      return [];
    }
    const { sections: hung, group: hungBy } = loadedSections;
    return wallSections(hung, { filters, group: hungBy });
  }, [fontsReady, filters, total, loadedSections]);
  const scroll = useWallScroll(
    sections,
    chosenRows,
    drawer.open && !drawer.sheet,
    state.anchorMoves,
    anchorRef,
    revealRef,
    onAnchor,
  );
  const { hang, scroller } = scroll;
  // Then the words on the empty wall are about that already.
  const unloaded = state.disconnected || state.loadError !== null;

  const stepTo = (rows: Rows) => {
    const hangAgain = () => {
      scroll.holdMiddle();
      onRowsChange(rows);
    };
    if (scroller) {
      animateStep(scroller, hangAgain);
    } else {
      hangAgain();
    }
  };

  return (
    <div
      ref={pageRef}
      className="wall-surface flex h-dvh flex-col overflow-clip"
    >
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
            <WallMenu
              attention={
                state.staleness && "The catalog may be out of date"
              }
            >
              {!scroll.rows && <RandomMenuSection random={random} />}
              <GroupChoice grouping={grouping} />
              <CatalogStatus state={state} onRescan={onRescan} />
              <CuratorMenuSection
                link={curatorLink}
                model={model}
                queue={queue.status}
                curateAgain={{
                  label: filtered
                    ? `Curate these ${worksLabel(works)}`
                    : "Curate everything again",
                  onOpen: () => setCuratingAgain(true),
                }}
              />
              <SetupLinks links={setupLinks} />
              <LightsChoice lights={lights} />
            </WallMenu>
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
          onFiltersChange={onFiltersChange}
          onHome={() => scroll.moveTo(0)}
          onStep={stepTo}
        />
        {curatingAgain && (
          <CurateAgainPanel
            filters={filters}
            filtered={filtered}
            onClose={() => setCuratingAgain(false)}
            onAdded={() => {
              setCuratingAgain(false);
              curatorLink.onOpen();
            }}
          />
        )}
        {drawer.open && (
          <FilterDrawer
            ref={drawer.drawerRef}
            id={DRAWER_ID}
            filters={filters}
            loaded={loadedOptions}
            view={drawer.view}
            sheet={drawer.sheet}
            narrow={drawer.narrow}
            snapshot={state.snapshot}
            onFiltersChange={onFiltersChange}
            onSavedSearchesChange={onSavedSearchesChange}
            onViewChange={drawer.changeView}
            onWordsUsed={drawer.focusStart}
            onOpenDetail={onOpenDetail}
            onClose={drawer.close}
            onCurate={
              model?.connected
                ? () => {
                    drawer.close();
                    setCuratingAgain(true);
                  }
                : undefined
            }
          />
        )}
      </header>
      <main className="relative min-h-0 flex-1" inert={covered}>
        <h1 className="sr-only">Artwall</h1>
        <p id="scan-status" role="status" className="sr-only">
          {state.scanStatus}
        </p>
        <section
          ref={scroll.setWall}
          id="wall"
          className={`absolute inset-0 ${besideDrawer ? "wall-beside-drawer" : ""}`}
          onClick={besideDrawer ? closeFromWall : undefined}
          aria-label="Artwork wall"
          aria-busy={state.loading || isScanning(state)}
        >
          {hang && (
            <HangingWall
              batches={state.batches}
              filters={filters}
              hang={hang}
              scroll={scroll}
              frames={frames.frames}
              onOpenDetail={onOpenDetail}
              onShow={onShow}
            />
          )}
          {state.total === 0 && (
            <EmptyWallMessage
              state={state}
              filters={filters}
              onRescan={onRescan}
              onReload={onReload}
              onClearFilters={() => onFiltersChange(initialFilters)}
            />
          )}
        </section>
        {closedNote ? (
          <PassingNotice text={closedNote} onPassed={onClosedNoteRead} />
        ) : random.error && !random.reason ? (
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
