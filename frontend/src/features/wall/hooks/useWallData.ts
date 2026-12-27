import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type RefObject,
} from "react";
import { flushSync } from "react-dom";
import { requestArtworkPage, type Artwork } from "@/lib/api";
import { errorMessage } from "@/lib/requestErrors";
import { groupOfFilters } from "@/lib/filterGrouping";
import type { Grouping } from "@/lib/wallGroups";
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
  type LoadedSections,
  type WallQuery,
  type WallState,
} from "@/lib/wallState";

// A fast scroll passes many batches. Asking for a few at a time means the next
// request is for where the wall is by then, not for everything it passed.
const MAX_BATCH_REQUESTS = 2;
// Words that are being typed are searched for once typing pauses.
const TYPING_PAUSE_MS = 200;

/**
 * Load the Active result set around the part of the wall being shown. New artwork
 * can shift every position, so the anchor then follows its artwork. The filters
 * decide what the sections are, and what the user chose does where they do not.
 */
export function useWallData(
  startFilters: FilterState,
  startGroup: Grouping,
  anchorRef: RefObject<ArtworkAnchor | null>,
) {
  const chosenGroupRef = useRef(startGroup);
  const groupFor = (next: FilterState) =>
    groupOfFilters(next) ?? chosenGroupRef.current;
  const [state, setState] = useState<WallState>(() => ({
    ...initialWallState,
    group: groupFor(startFilters),
  }));
  const [filters, setFilters] = useState<FilterState>(startFilters);
  // Requests finish between renders, so they work with the latest values.
  const stateRef = useRef(state);
  const filtersRef = useRef(filters);
  const shownRef = useRef<PositionRange>(rangeAround(anchorRef.current));
  // Where the user may go next, which loads after what is shown.
  const aheadRef = useRef<PositionRange | null>(null);
  const requestsRef = useRef(new AbortController());
  const pendingRef = useRef(new Set<number>());
  const typingRef = useRef<number | undefined>(undefined);
  // Kept for when the wall is the same again.
  const knownSectionsRef = useRef<LoadedSections | null>(null);
  // A snapshot that was published while the wall was loading.
  const publishedRef = useRef<number | null>(null);

  const update = useCallback((change: Partial<WallState>) => {
    stateRef.current = { ...stateRef.current, ...change };
    setState(stateRef.current);
  }, []);

  /**
   * Replace everything loaded, including the part of the wall being shown. A load
   * that a snapshot came in between of starts again with how far the anchor turned
   * out to have moved. It then asks for everything at once, so that however slow the
   * connection is, the answers are from the same moment.
   */
  const load = useCallback(async (expected: number | null) => {
    window.clearTimeout(typingRef.current);
    requestsRef.current.abort();
    const requests = new AbortController();
    requestsRef.current = requests;
    pendingRef.current.clear();
    update({ loading: true });
    const current: WallQuery = {
      filters: filtersRef.current,
      group: stateRef.current.group,
    };
    // The anchor may be somewhere that was not shown yet.
    const numbersAt = (distance: number) => {
      const ranges = [shownRef.current, rangeAround(anchorRef.current)];
      const around = ranges.flatMap(({ start, end }) =>
        batchesIn({ start: start + distance, end: end + distance }),
      );
      return [...new Set([0, ...around])];
    };
    const requestAt = (distance: number) =>
      requestWall(
        current,
        numbersAt(distance),
        knownSectionsRef.current,
        requests.signal,
        expected !== null,
      );
    try {
      const shifting = requestAnchorShift(
        stateRef.current,
        anchorRef.current,
        current,
        requests.signal,
      );
      const [shift, loaded] =
        expected === null
          ? await shifting.then(
              async (found) => [found, await requestAt(found.distance)] as const,
            )
          : await Promise.all([shifting, requestAt(expected)]);
      if (requests.signal.aborted) {
        return;
      }
      const { place } = shift;
      const anchor = anchorRef.current;
      const followed =
        loaded &&
        anchor &&
        followAnchor(
          anchor,
          stateRef.current,
          { ...loaded, group: current.group },
          shift,
        );
      if (
        !loaded ||
        (expected !== null && expected !== shift.distance) ||
        (place && place.snapshot !== loaded.first.snapshot) ||
        (anchor && !followed)
      ) {
        // A scan published or the user moved on in between, so what was loaded
        // does not fit together.
        void load(shift.distance);
        return;
      }
      const { first, batches, sections } = loaded;
      const { catalogTotal, anchorMoves } = stateRef.current;
      const change: Partial<WallState> = {
        batches,
        total: first.total,
        works: first.works,
        snapshot: first.snapshot,
        sections,
        catalogTotal: isFiltered(current.filters) ? catalogTotal : first.works,
        loading: false,
        loadError: null,
        anchorCheck: checkAnchor(stateRef.current, shift),
      };
      knownSectionsRef.current = sections;
      anchorRef.current = followed;
      if (followed?.position !== anchor?.position) {
        // At once, so that no scroll comes between the anchor and its new wall.
        flushSync(() => update({ ...change, anchorMoves: anchorMoves + 1 }));
      } else {
        update(change);
      }
      const published = publishedRef.current;
      publishedRef.current = null;
      if (published !== null && published !== first.snapshot) {
        void load(null);
        return;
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
  const reload = useCallback(() => load(null), [load]);

  /** Load a newly published snapshot. A load that is under way finishes first:
   * while the Curator works, there may be a next snapshot before it ever does. */
  const followSnapshot = useCallback(
    async (snapshot: number) => {
      if (stateRef.current.loading) {
        publishedRef.current = snapshot;
      } else {
        await reload();
      }
    },
    [reload],
  );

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
        void reload();
        return;
      }
      const batches = new Map(stateRef.current.batches).set(batch, page.items);
      update({ batches, loadError: null });
      fillRef.current();
    } catch (error: unknown) {
      if (!signal.aborted) {
        pendingRef.current.delete(batch);
        if (!batchesIn(shownRef.current).includes(batch) && isAhead(batch)) {
          // Nobody waits for it yet. Once the wall gets there, it is asked for again.
          return;
        }
        update({
          loadError: `More artwork could not be loaded. ${errorMessage(error)}`,
        });
      }
    }
  };

  /** Request what is missing from the part of the wall being shown, and then from
   * where the user may go next. */
  const fill = () => {
    const { batches, loading, total } = stateRef.current;
    if (loading || !pace.isResting()) {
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

  /** Load the wall around a position ahead of time. */
  const loadAhead = useCallback((position: number) => {
    aheadRef.current = {
      start: Math.max(0, position - PREFETCH),
      end: position + PREFETCH,
    };
    fillRef.current();
  }, []);

  useEffect(() => {
    void reload();
    return () => {
      window.clearTimeout(typingRef.current);
      requestsRef.current.abort();
      pace.stop();
    };
  }, [pace, reload]);

  /** Load the artworks that match the filters, around an anchor or the start. While
   * the user types, that waits for a pause. */
  const restart = (
    next: FilterState,
    anchor: ArtworkAnchor | null,
    typing = false,
  ) => {
    filtersRef.current = next;
    setFilters(next);
    anchorRef.current = anchor;
    shownRef.current = rangeAround(anchor);
    aheadRef.current = null;
    update({
      batches: new Map(),
      total: 0,
      works: 0,
      group: groupFor(next),
      sections: null,
      loadError: null,
    });
    if (typing) {
      // What is on its way is for other words.
      requestsRef.current.abort();
      update({ loading: true });
      window.clearTimeout(typingRef.current);
      typingRef.current = window.setTimeout(
        () => void reload(),
        TYPING_PAUSE_MS,
      );
    } else {
      void reload();
    }
  };

  /** Return to an anchor, loading only when what is there does not fit it. */
  const returnTo = (next: FilterState, anchor: ArtworkAnchor | null) => {
    const { batches, loading } = stateRef.current;
    const inPlace =
      !anchor?.artworkId ||
      artworkAt(batches, anchor.position)?.id === anchor.artworkId;
    if (
      !inPlace ||
      filterSearch(next) !== filterSearch(filtersRef.current) ||
      groupFor(next) !== stateRef.current.group
    ) {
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

  /** Group the wall by something else, unless the filters make the groups. */
  const regroup = (group: Grouping) => {
    chosenGroupRef.current = group;
    if (groupFor(filtersRef.current) !== stateRef.current.group) {
      restart(filtersRef.current, null);
    }
  };

  const favoriteChanged = (updated: Artwork) => {
    update({ batches: withArtwork(stateRef.current.batches, updated) });
    const { loading, group } = stateRef.current;
    // The Favorites are a collection too.
    if (loading || group === "collection" || filtersRef.current.favoritesOnly) {
      void reload();
    }
  };

  /** Saved searches are collections, and change without a new snapshot. */
  const savedSearchesChanged = () => {
    if (stateRef.current.group === "collection") {
      void reload();
    }
  };

  /** Show an edit at once, and what it does to the result set soon after. */
  const artworkEdited = (updated: Artwork) => {
    update({ batches: withArtwork(stateRef.current.batches, updated) });
    void reload();
  };

  const rescan = useScans(stateRef, update, reload, followSnapshot);

  return {
    state,
    filters,
    reload,
    showPositions,
    loadAhead,
    restart,
    regroup,
    returnTo,
    favoriteChanged,
    savedSearchesChanged,
    artworkEdited,
    rescan,
  };
}
