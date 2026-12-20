import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type RefObject,
} from "react";
import { flushSync } from "react-dom";
import {
  errorMessage,
  requestArtworkPage,
  type Artwork,
} from "@/lib/api";
import { filterSearch } from "@/lib/navigation/filterParameters";
import { createJumpPace } from "@/features/wall/lib/jumpPace";
import { useScans } from "./useScans";
import {
  checkAnchor,
  followAnchor,
  requestAnchorShift,
  type ArtworkAnchor,
} from "@/lib/navigation/wallAnchor";
import {
  batchesIn,
  batchUrl,
  PREFETCH,
  rangeAround,
  requestWall,
  type PositionRange,
} from "@/lib/navigation/wallRequest";
import {
  artworkAt,
  BATCH_SIZE,
  initialWallState,
  isFiltered,
  withArtwork,
  type FilterState,
  type WallState,
} from "@/lib/wallState";

// A fast scroll passes many batches. Asking for a few at a time means the next
// request is for where the wall is by then, not for everything it passed.
const MAX_BATCH_REQUESTS = 2;

/**
 * Load the Active result set around the part of the wall being shown. New artwork
 * can shift every position, so the anchor then follows its artwork.
 */
export function useWallData(
  startFilters: FilterState,
  anchorRef: RefObject<ArtworkAnchor | null>,
) {
  const [state, setState] = useState<WallState>(initialWallState);
  const [filters, setFilters] = useState<FilterState>(startFilters);
  // Requests finish between renders, so they work with the latest values.
  const stateRef = useRef(state);
  const filtersRef = useRef(filters);
  const shownRef = useRef<PositionRange>(rangeAround(anchorRef.current));
  const requestsRef = useRef(new AbortController());
  const pendingRef = useRef(new Set<number>());

  const update = useCallback((change: Partial<WallState>) => {
    stateRef.current = { ...stateRef.current, ...change };
    setState(stateRef.current);
  }, []);

  /** Replace everything loaded, including the part of the wall being shown. */
  const reload = useCallback(async () => {
    requestsRef.current.abort();
    const requests = new AbortController();
    requestsRef.current = requests;
    pendingRef.current.clear();
    update({ loading: true });
    const current = filtersRef.current;
    try {
      const shift = await requestAnchorShift(
        stateRef.current.batches,
        anchorRef.current,
        current,
        requests.signal,
      );
      const shifted = ({ start, end }: PositionRange) =>
        batchesIn({
          start: start + shift.distance,
          end: end + shift.distance,
        });
      // The anchor may be somewhere that was not shown yet.
      const numbers = [
        ...new Set([
          0,
          ...shifted(shownRef.current),
          ...shifted(rangeAround(anchorRef.current)),
        ]),
      ];
      const loaded = await requestWall(
        current,
        numbers,
        stateRef.current.folderSections,
        requests.signal,
      );
      if (requests.signal.aborted) {
        return;
      }
      const { place } = shift;
      const anchor = anchorRef.current;
      const followed =
        loaded &&
        anchor &&
        followAnchor(anchor, stateRef.current.batches, loaded.batches, shift);
      if (
        !loaded ||
        (place && place.snapshot !== loaded.first.snapshot) ||
        (anchor && !followed)
      ) {
        // A scan published or the user moved on in between, so what was loaded
        // does not fit together.
        void reload();
        return;
      }
      const { first, batches, folderSections } = loaded;
      const { catalogTotal, anchorMoves } = stateRef.current;
      const change: Partial<WallState> = {
        batches,
        total: first.total,
        snapshot: first.snapshot,
        folderSections,
        catalogTotal: isFiltered(current) ? catalogTotal : first.total,
        loading: false,
        loadError: null,
        anchorCheck: checkAnchor(stateRef.current, shift),
      };
      anchorRef.current = followed;
      if (followed?.position !== anchor?.position) {
        // At once, so that no scroll comes between the anchor and its new wall.
        flushSync(() => update({ ...change, anchorMoves: anchorMoves + 1 }));
      } else {
        update(change);
      }
      fillRef.current();
    } catch (error: unknown) {
      if (!requests.signal.aborted) {
        // Stop the other batches, but let scrolling load again.
        requests.abort();
        requestsRef.current = new AbortController();
        update({
          loading: false,
          loadError: `The catalog could not be loaded. ${errorMessage(error)}`,
        });
      }
    }
  }, [anchorRef, update]);

  const loadBatch = async (batch: number) => {
    const { signal } = requestsRef.current;
    const previous = stateRef.current.batches.get(batch - 1)?.at(-1);
    pendingRef.current.add(batch);
    try {
      const page = await requestArtworkPage(
        batchUrl(filtersRef.current, batch, previous?.id),
        { signal },
      );
      if (signal.aborted) {
        return;
      }
      pendingRef.current.delete(batch);
      const { snapshot, total } = stateRef.current;
      if (page.snapshot !== snapshot || page.total !== total) {
        // Positions no longer mean the same artworks.
        void reload();
        return;
      }
      const batches = new Map(stateRef.current.batches).set(batch, page.items);
      update({ batches, loadError: null });
      fillRef.current();
    } catch (error: unknown) {
      if (!signal.aborted) {
        pendingRef.current.delete(batch);
        update({
          loadError: `More artwork could not be loaded. ${errorMessage(error)}`,
        });
      }
    }
  };

  /** Request what is missing from the part of the wall being shown. */
  const fill = () => {
    const { batches, loading, total } = stateRef.current;
    if (loading || !pace.isResting()) {
      return;
    }
    for (const batch of batchesIn(shownRef.current)) {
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
  // Dragging along the wall map jumps again and again. Load only where it rests.
  const [pace] = useState(() => createJumpPace(() => fillRef.current()));

  const showPositions = useCallback((start: number, end: number) => {
    const before = shownRef.current;
    const shown = { start: Math.max(0, start - PREFETCH), end: end + PREFETCH };
    shownRef.current = shown;
    if (shown.start >= before.end || shown.end <= before.start) {
      pace.jumped();
    }
    fillRef.current();
  }, [pace]);

  useEffect(() => {
    void reload();
    return () => {
      requestsRef.current.abort();
      pace.stop();
    };
  }, [pace, reload]);

  /** Load the artworks that match the filters, around an anchor or the start. */
  const restart = (next: FilterState, anchor: ArtworkAnchor | null) => {
    filtersRef.current = next;
    setFilters(next);
    anchorRef.current = anchor;
    shownRef.current = rangeAround(anchor);
    update({ batches: new Map(), total: 0, loadError: null });
    void reload();
  };

  /** Return to an anchor, loading only when what is there does not fit it. */
  const returnTo = (next: FilterState, anchor: ArtworkAnchor | null) => {
    const { batches, loading } = stateRef.current;
    const inPlace =
      !anchor?.artworkId ||
      artworkAt(batches, anchor.position)?.id === anchor.artworkId;
    if (!inPlace || filterSearch(next) !== filterSearch(filtersRef.current)) {
      restart(next, anchor);
      return;
    }
    anchorRef.current = anchor;
    if (loading) {
      // What is on its way may be for another part of the wall.
      shownRef.current = rangeAround(anchor);
      void reload();
    }
  };

  const favoriteChanged = (updated: Artwork) => {
    update({ batches: withArtwork(stateRef.current.batches, updated) });
    if (stateRef.current.loading || filtersRef.current.favoritesOnly) {
      void reload();
    }
  };

  /** Show an edit at once, and what it does to the result set soon after. */
  const artworkEdited = (updated: Artwork) => {
    update({ batches: withArtwork(stateRef.current.batches, updated) });
    void reload();
  };

  const rescan = useScans(stateRef, update, reload);

  return {
    state,
    filters,
    reload,
    showPositions,
    restart,
    returnTo,
    favoriteChanged,
    artworkEdited,
    rescan,
  };
}
