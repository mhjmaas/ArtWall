import { useRef, type ReactNode } from "react";
import Logo from "@/components/Logo";
import AddPictureButton from "@/features/adding/AddPictureButton";
import { RandomIconButton } from "@/features/random-work/RandomWork";
import type { Rows } from "@/lib/hangGroups";
import SearchField from "@/features/filters/components/SearchField";
import StepButtons from "@/features/wall/components/StepButtons";
import type { FilterDrawerControls } from "@/features/filters/hooks/useFilterDrawer";
import type { RandomWork } from "@/features/random-work/useRandomWork";
import type { WallScroll } from "@/features/wall/hooks/useWallScroll";
import type { MapWays } from "@/features/wall/hooks/useWallWays";
import WallMap from "@/features/wall/components/WallMap";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { hangsInSeveral } from "@/lib/wallPlaces";
import {
  activeFilterCount,
  type ChangeFilters,
  type FilterState,
  type WallState,
} from "@/lib/wallState";
import { messages } from "./language/messages";

interface WallLedgeProps {
  state: WallState;
  filters: FilterState;
  scroll: WallScroll;
  random: RandomWork;
  fontsReady: boolean;
  drawerId: string;
  drawer: FilterDrawerControls;
  /** The menu at the end of the ledge. */
  menu: ReactNode;
  /** How far the Curator is, before the tools, on wide screens. */
  curating: ReactNode;
  /** What is on the favorite Frame, on wide screens. */
  onFrame: ReactNode;
  onFiltersChange: ChangeFilters;
  onHome: () => void;
  mapWays: MapWays;
  onStep: (rows: Rows) => void;
  onAddPicture: () => void;
}

/** The ledge under the wall. */
export default function WallLedge({
  state,
  filters,
  scroll,
  random,
  fontsReady,
  drawerId,
  drawer,
  menu,
  curating,
  onFrame,
  onFiltersChange,
  onHome,
  mapWays,
  onStep,
  onAddPicture,
}: WallLedgeProps) {
  const { ledge } = useMessages(messages);
  const { works } = useMessages(sharedMessages);
  const active = activeFilterCount(filters);
  let placeholder = ledge.search;
  if (active > 0) {
    placeholder = ledge.addWords;
  } else if (state.catalogTotal) {
    placeholder = ledge.searchWorks(state.catalogTotal);
  }

  // While new results load, the number before them is closer than none.
  const matchesRef = useRef(state.works);
  if (!state.loading) {
    matchesRef.current = state.works;
  }
  // A wall that still loads is most likely at its start.
  const logoOnWall = scroll.showsLogo && (scroll.hang !== null || state.loading);
  // Then there is nothing to step closer to or to choose from.
  const hasNoArt = state.catalogTotal === 0;
  const matches = matchesRef.current;

  return (
    <div className={`wall-ledge ledge ${drawer.open ? "wall-ledge-finding" : ""}`}>
      <button
        type="button"
        className="ledge-logo max-sm:hidden"
        data-away={logoOnWall || undefined}
        aria-label={ledge.logo}
        onClick={onHome}
      >
        <Logo />
      </button>
      <SearchField
        filters={filters}
        called={state.called}
        placeholder={placeholder}
        fontsReady={fontsReady}
        onFiltersChange={onFiltersChange}
        onUse={drawer.openForSearch}
        onShowAll={drawer.toggleAllFilters}
        onLastRemoved={() => drawer.drawerButtonRef.current?.focus()}
        onLeaveDown={drawer.focusOptions}
        inputRef={drawer.searchRef}
      />
      {drawer.open ? (
        <>
          <button
            ref={drawer.drawerButtonRef}
            type="button"
            className="button button-filled ml-auto tabular-nums max-sm:px-3"
            aria-busy={state.loading}
            onClick={drawer.close}
          >
            {ledge.show(matches)}
          </button>
          <p className="sr-only" role="status">
            {works(matches)}
          </p>
        </>
      ) : (
        <>
          <button
            ref={drawer.drawerButtonRef}
            type="button"
            className="button max-sm:px-3"
            aria-expanded={false}
            aria-controls={drawerId}
            onClick={drawer.openToChoose}
          >
            {ledge.filters(active)}
          </button>
          {scroll.hang && (
            <WallMap
              hang={scroll.hang}
              position={scroll.position}
              bySection={hangsInSeveral(state)}
              ways={mapWays}
            />
          )}
          {curating}
          <div className="wall-tools">
            {scroll.rows && !hasNoArt && (
              <>
                <StepButtons rows={scroll.rows} onStep={onStep} />
                <RandomIconButton random={random} />
              </>
            )}
            {scroll.rows && <AddPictureButton onPress={onAddPicture} />}
            {onFrame}
            {menu}
          </div>
        </>
      )}
    </div>
  );
}
