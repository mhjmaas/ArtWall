import { useRef, type RefObject } from "react";
import { replaceEntry, savedPair } from "./historyEntry";
import { wallPath } from "./routing";
import type { ArtworkAnchor } from "./wallAnchor";
import { artworkAt, type FilterState, type WallState } from "./wallState";

// Browsers limit how often a page may write its address, so typing and scrolling
// write it once they pause.
const SAVE_DELAY_MS = 200;

/** Keep the filters and the anchor of the wall in its entry in the browser's history. */
export function useWallEntry(
  anchorRef: RefObject<ArtworkAnchor | null>,
  { batches }: WallState,
  filters: FilterState,
) {
  const timerRef = useRef<number | undefined>(undefined);
  /** How the entry belongs with the one for the filters that cover the wall. */
  const pairRef = useRef(savedPair());

  const cancel = () => window.clearTimeout(timerRef.current);
  const save = () => {
    cancel();
    const anchor = anchorRef.current;
    const held = anchor && artworkAt(batches, anchor.position);
    replaceEntry(
      {
        anchor: anchor && { ...anchor, artworkId: held?.id ?? anchor.artworkId },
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
