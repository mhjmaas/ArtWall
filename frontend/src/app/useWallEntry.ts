import { useRef, type RefObject } from "react";
import { replaceEntry, savedPair } from "@/lib/navigation/historyEntry";
import { wallPath } from "@/lib/navigation/routing";
import type { ArtworkAnchor } from "@/lib/navigation/wallAnchor";
import { sectionAt } from "@/lib/wallPlaces";
import { artworkAt, type FilterState, type WallState } from "@/lib/wallState";

// Browsers limit how often a page may write its address, so typing and scrolling
// write it once they pause.
const SAVE_DELAY_MS = 200;

/** Keep the filters and the anchor of the wall in its entry in the browser's history. */
export function useWallEntry(
  anchorRef: RefObject<ArtworkAnchor | null>,
  state: WallState,
  filters: FilterState,
) {
  const timerRef = useRef<number | undefined>(undefined);
  /** How the entry belongs with the one for the filters that cover the wall. */
  const pairRef = useRef(savedPair());

  const cancel = () => window.clearTimeout(timerRef.current);
  const save = () => {
    cancel();
    const anchor = anchorRef.current;
    const held = anchor && artworkAt(state.batches, anchor.position);
    replaceEntry(
      {
        anchor: anchor && {
          ...anchor,
          artworkId: held?.id ?? anchor.artworkId,
          section: sectionAt(state, anchor.position) ?? anchor.section,
        },
        ...pairRef.current,
      },
      wallPath(filters),
    );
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
  return { pairRef, save, saveSoon, cancel };
}
