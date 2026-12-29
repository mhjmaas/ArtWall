import { useRef, useState, type RefObject } from "react";
import { requestArtworkPage } from "@/lib/api";
import { createJumpPace } from "@/features/wall/lib/jumpPace";
import { asError } from "@/lib/requestErrors";
import type { WallAnchor } from "@/lib/navigation/wallAnchor";
import {
  batchesIn,
  batchUrl,
  PREFETCH,
  rangeAround,
  type PositionRange,
} from "@/lib/navigation/wallRequest";
import {
  BATCH_SIZE,
  type FilterState,
  type WallState,
} from "@/lib/wallState";

// A fast scroll passes many batches. Asking for a few at a time means the next
// request is for where the wall is by then, not for everything it passed.
const MAX_BATCH_REQUESTS = 2;

export interface WallBatches {
  /** The part of the wall that is on the screen, with what is close to it. */
  shown: () => PositionRange;
  /** The wall is around this anchor now, or at its start. Nothing loads yet. */
  showAround: (anchor: WallAnchor | null) => void;
  /** Nothing is to load ahead of time any more. */
  forgetAhead: () => void;
  /** Stop what is on its way, for a load of everything. Its signal says when that is
   * not wanted any more either. */
  startOver: () => AbortController;
  /** Stop what is on its way, and let scrolling load again. */
  stop: () => void;
  /** Request what is missing from the part of the wall being shown, and then from
   * where the user may go next. */
  fill: () => void;
  showPositions: (start: number, end: number) => void;
  /** Load the wall around a position ahead of time. */
  loadAhead: (position: number) => void;
  /** The wall goes away. */
  end: () => void;
}

/** Load the batches of the wall that are shown, as it moves along. */
export function useWallBatches(
  startAnchor: WallAnchor | null,
  stateRef: RefObject<WallState>,
  filtersRef: RefObject<FilterState>,
  update: (change: Partial<WallState>) => void,
  reload: () => void,
): WallBatches {
  const shownRef = useRef<PositionRange>(rangeAround(startAnchor));
  // Where the user may go next, which loads after what is shown.
  const aheadRef = useRef<PositionRange | null>(null);
  const requestsRef = useRef(new AbortController());
  const pendingRef = useRef(new Set<number>());

  const isAhead = (batch: number) =>
    aheadRef.current !== null && batchesIn(aheadRef.current).includes(batch);

  const loadBatch = async (batch: number) => {
    const { signal } = requestsRef.current;
    const previous = stateRef.current.batches.get(batch - 1)?.at(-1);
    pendingRef.current.add(batch);
    try {
      const page = await requestArtworkPage(
        batchUrl(
          { filters: filtersRef.current, group: stateRef.current.group },
          batch,
          previous?.id,
        ),
        { signal },
      );
      if (signal.aborted) {
        return;
      }
      pendingRef.current.delete(batch);
      const { snapshot, total } = stateRef.current;
      if (page.snapshot !== snapshot || page.total !== total) {
        // Positions no longer mean the same artworks.
        reload();
        return;
      }
      const batches = new Map(stateRef.current.batches).set(batch, page.items);
      update({ batches, loadProblem: null });
      fillRef.current();
    } catch (error: unknown) {
      if (!signal.aborted) {
        pendingRef.current.delete(batch);
        if (!batchesIn(shownRef.current).includes(batch) && isAhead(batch)) {
          // Nobody waits for it yet. Once the wall gets there, it is asked for again.
          return;
        }
        update({
          loadProblem: { of: "more", error: asError(error) },
        });
      }
    }
  };

  /** Load what a drag passes right now, one batch at a time. */
  const glance = () => {
    const { start, end } = shownRef.current;
    const batch = Math.floor((start + end) / 2 / BATCH_SIZE);
    if (
      pendingRef.current.size === 0 &&
      !stateRef.current.batches.has(batch) &&
      pace.mayGlance()
    ) {
      void loadBatch(batch);
    }
  };

  const fill = () => {
    const { batches, loading, total } = stateRef.current;
    if (loading) {
      return;
    }
    if (!pace.isResting()) {
      glance();
      return;
    }
    const ahead = aheadRef.current ? batchesIn(aheadRef.current) : [];
    for (const batch of [...batchesIn(shownRef.current), ...ahead]) {
      if (pendingRef.current.size >= MAX_BATCH_REQUESTS) {
        return;
      }
      const exists = batch * BATCH_SIZE < total;
      if (exists && !batches.has(batch) && !pendingRef.current.has(batch)) {
        void loadBatch(batch);
      }
    }
  };
  const fillRef = useRef(fill);
  fillRef.current = fill;
  // Dragging along the wall map jumps again and again. It loads all of the wall only
  // where it rests.
  const [pace] = useState(() => createJumpPace(() => fillRef.current()));

  // The same for as long as the wall is there.
  const [batches] = useState<WallBatches>(() => ({
    shown: () => shownRef.current,
    showAround: (anchor) => {
      shownRef.current = rangeAround(anchor);
    },
    forgetAhead: () => {
      aheadRef.current = null;
    },
    startOver: () => {
      requestsRef.current.abort();
      requestsRef.current = new AbortController();
      pendingRef.current.clear();
      return requestsRef.current;
    },
    stop: () => {
      requestsRef.current.abort();
      requestsRef.current = new AbortController();
    },
    fill: () => fillRef.current(),
    showPositions: (start, end) => {
      const before = shownRef.current;
      const shown = {
        start: Math.max(0, start - PREFETCH),
        end: end + PREFETCH,
      };
      shownRef.current = shown;
      if (shown.start >= before.end || shown.end <= before.start) {
        pace.jumped();
      }
      fillRef.current();
    },
    loadAhead: (position) => {
      aheadRef.current = {
        start: Math.max(0, position - PREFETCH),
        end: position + PREFETCH,
      };
      fillRef.current();
    },
    end: () => {
      requestsRef.current.abort();
      pace.stop();
    },
  }));
  return batches;
}
