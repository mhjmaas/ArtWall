import { useRef, type ReactNode } from "react";
import { RandomIconButton } from "./RandomWork";
import type { Rows } from "./hangGroups";
import SearchField from "./SearchField";
import StepButtons from "./StepButtons";
import type { FilterDrawerControls } from "./useFilterDrawer";
import type { RandomWork } from "./useRandomWork";
import type { WallScroll } from "./useWallScroll";
import WallMap from "./WallMap";
import {
  activeFilterCount,
  worksLabel,
  type FilterState,
  type WallState,
} from "./wallState";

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
  onFiltersChange: (filters: FilterState) => void;
  onHome: () => void;
  onStep: (rows: Rows) => void;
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
  onFiltersChange,
  onHome,
  onStep,
}: WallLedgeProps) {
  const active = activeFilterCount(filters);
  let placeholder = "Search artwork";
  if (active > 0) {
    placeholder = "Add words";
  } else if (state.catalogTotal) {
    placeholder = `Search ${state.catalogTotal.toLocaleString("en")} works`;
  }

  // While new results load, the number before them is closer than none.
  const matchesRef = useRef(state.total);
  if (!state.loading) {
    matchesRef.current = state.total;
  }
  const matches = worksLabel(matchesRef.current);

  return (
    <div className={`wall-ledge ledge ${drawer.open ? "wall-ledge-finding" : ""}`}>
      <button
        type="button"
        className="wordmark hidden sm:block"
        aria-label="Artwall, back to the start of the wall"
        onClick={onHome}
      >
        Artwall
      </button>
      <SearchField
        filters={filters}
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
            Show {matches}
          </button>
          <p className="sr-only" role="status">
            {matches}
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
            {active > 0 ? `Filters, ${active} on` : "Filters"}
          </button>
          {scroll.hang && (
            <WallMap
              hang={scroll.hang}
              position={scroll.position}
              onJump={scroll.jumpTo}
            />
          )}
          <div className="wall-tools">
            {scroll.rows && (
              <>
                <StepButtons rows={scroll.rows} onStep={onStep} />
                <RandomIconButton random={random} />
              </>
            )}
            {menu}
          </div>
        </>
      )}
    </div>
  );
}
