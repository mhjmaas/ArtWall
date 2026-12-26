import { useRef, type RefObject } from "react";
import { replaceEntry, savedPair } from "@/lib/navigation/historyEntry";
import { keepPlace } from "@/lib/navigation/keptPlace";
import { wallPath } from "@/lib/navigation/routing";
import type { ArtworkAnchor } from "@/lib/navigation/wallAnchor";
import { sectionAt } from "@/lib/wallPlaces";
import {
  artworkAt,
  isFiltered,
  type FilterState,
  type WallState,
} from "@/lib/wallState";

// Browsers limit how often a page may write its address, so typing and scrolling
// write it once they pause.
const SAVE_DELAY_MS = 200;

/** Keep the filters and the anchor of the wall in its entry in the browser's history,
 * and where the user went on the wall for the next visit. */
export function useWallEntry(
  anchorRef: RefObject<ArtworkAnchor | null>,
  state: WallState,
  filters: FilterState,
) {
  const timerRef = useRef<number | undefined>(undefined);
  /** How the entry belongs with the one for the filters that cover the wall. */
  const pairRef = useRef(savedPair());
  /** The user went somewhere on the wall since the last time it was kept. A search
   * brings the wall to its start too, but leaves the place for the next visit. */
  const movedRef = useRef(false);

  const cancel = () => window.clearTimeout(timerRef.current);
  const save = () => {
    cancel();
    const anchor = anchorRef.current;
    const held = anchor && artworkAt(state.batches, anchor.position);
    const kept = anchor && {
      ...anchor,
      artworkId: held?.id ?? anchor.artworkId,
      section: sectionAt(state, anchor.position) ?? anchor.section,
    };
    replaceEntry({ anchor: kept, ...pairRef.current }, wallPath(filters));
    if (movedRef.current && !isFiltered(filters)) {
      keepPlace(kept, state.group);
    }
    movedRef.current = false;
  };
  const saveRef = useRef(save);
  saveRef.current = save;
  const saveSoon = () => {
    cancel();
    timerRef.current = window.setTimeout(
      () => saveRef.current(),
      SAVE_DELAY_MS,
    );
  };
  const movedOnWall = () => {
    movedRef.current = true;
    saveSoon();
  };
  /** The wall starts over with other filters. */
  const filtersChanged = () => {
    movedRef.current = false;
    saveSoon();
  };
  return { pairRef, save, saveSoon, movedOnWall, filtersChanged, cancel };
}
