import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type RefObject,
} from "react";
import { flushSync } from "react-dom";
import type { Artwork } from "@/lib/api";
import { asError } from "@/lib/requestErrors";
import { groupOfFilters } from "@/lib/filterGrouping";
import type { Grouping } from "@/lib/wallGroups";
import { sectionAt } from "@/lib/wallPlaces";
import { createFilterNames } from "@/lib/navigation/filterNames";
import { filterSearch } from "@/lib/navigation/filterParameters";
import { useScans } from "./useScans";
import { useWallBatches } from "./useWallBatches";
import {
  checkAnchor,
  followAnchor,
  requestAnchorShift,
  type ArtworkAnchor,
} from "@/lib/navigation/wallAnchor";
import {
  batchesIn,
  rangeAround,
  requestWall,
} from "@/lib/navigation/wallRequest";
import {
  artworkAt,
  initialWallState,
  isFiltered,
  withArtwork,
  type FilterState,
  type LoadedSections,
  type WallQuery,
  type WallState,
} from "@/lib/wallState";

// Words that are being typed are searched for once typing pauses.
const TYPING_PAUSE_MS = 200;
// How far the first work is on the screen at the start of the wall, after its heading.
const START_SHARE = 0.3;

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
  const typingRef = useRef<number | undefined>(undefined);
  // Kept for when the wall is the same again.
  const knownSectionsRef = useRef<LoadedSections | null>(null);
  // A snapshot that was published while the wall was loading.
  const publishedRef = useRef<number | null>(null);
  const [filterNames] = useState(createFilterNames);
  // The first work is held, although the wall is at its start.
  const holdsStartRef = useRef(false);

  const update = useCallback((change: Partial<WallState>) => {
    stateRef.current = { ...stateRef.current, ...change };
    setState(stateRef.current);
  }, []);
  // Loading a batch can find out that everything has to load again.
  const reloadRef = useRef<() => void>(() => undefined);
  const shownBatches = useWallBatches(
    anchorRef.current,
    stateRef,
    filtersRef,
    update,
    () => reloadRef.current(),
  );

  /**
   * Replace everything loaded, including the part of the wall being shown. A load
   * that a snapshot came in between of starts again with how far the anchor turned
   * out to have moved. It then asks for everything at once, so that however slow the
   * connection is, the answers are from the same moment.
   */
  const load = useCallback(async (expected: number | null) => {
    window.clearTimeout(typingRef.current);
    const requests = shownBatches.startOver();
    update({ loading: true });
    const current: WallQuery = {
      filters: filtersRef.current,
      group: stateRef.current.group,
    };
    // The anchor may be somewhere that was not shown yet.
    const numbersAt = (distance: number) => {
      const ranges = [shownBatches.shown(), rangeAround(anchorRef.current)];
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
        changed: new Set(),
        total: first.total,
        works: first.works,
        snapshot: first.snapshot,
        sections,
        called: sections.called,
        catalogTotal: isFiltered(current.filters) ? catalogTotal : first.works,
        loading: false,
        loadProblem: null,
        anchorCheck: checkAnchor(stateRef.current, shift),
      };
      knownSectionsRef.current = sections;
      const named = filterNames.follow(current.filters, sections.renamed);
      if (named !== current.filters) {
        filtersRef.current = named;
        setFilters(named);
      }
      const staysAtStart = holdsStartRef.current && followed?.position === 0;
      holdsStartRef.current = false;
      anchorRef.current = staysAtStart ? null : followed;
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
      shownBatches.fill();
    } catch (error: unknown) {
      if (!requests.signal.aborted) {
        // Stop the other batches, but let scrolling load again.
        shownBatches.stop();
        update({
          // Nothing tells soon where they hang.
          changed: new Set(),
          loading: false,
          loadProblem: { of: "catalog", error: asError(error) },
        });
      }
    }
  }, [anchorRef, filterNames, shownBatches, update]);
  const reload = useCallback(() => load(null), [load]);
  reloadRef.current = () => void reload();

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

  useEffect(() => {
    void reload();
    return () => {
      window.clearTimeout(typingRef.current);
      shownBatches.end();
    };
  }, [shownBatches, reload]);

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
    shownBatches.showAround(anchor);
    shownBatches.forgetAhead();
    update({
      batches: new Map(),
      total: 0,
      works: 0,
      group: groupFor(next),
      sections: null,
      loadProblem: null,
    });
    if (typing) {
      // What is on its way is for other words.
      shownBatches.stop();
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
      shownBatches.showAround(anchor);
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

  /** Show a work that changed at once, and what that does to the result set soon after,
   * when it can do anything. */
  const workChanged = (updated: Artwork, canMove: boolean) => {
    const { batches, changed, loading } = stateRef.current;
    update({
      batches: withArtwork(batches, updated),
      changed: canMove ? new Set(changed).add(updated.id) : changed,
    });
    // What is on its way can still have the work as it was.
    if (canMove || loading) {
      void reload();
    }
  };

  const favoriteChanged = (updated: Artwork) =>
    workChanged(
      updated,
      // The Favorites are a collection too.
      stateRef.current.group === "collection" ||
        filtersRef.current.favoritesOnly,
    );

  /** Saved searches are collections, and change without a new snapshot. */
  const savedSearchesChanged = () => {
    if (stateRef.current.group === "collection") {
      void reload();
    }
  };

  const artworkEdited = (updated: Artwork) => workChanged(updated, true);

  /** Groups hang in the order of their names, so another language can take what is on the
   * screen elsewhere. Hold it there also at the start, which nothing else holds. */
  const holdStart = useCallback(() => {
    const first = artworkAt(stateRef.current.batches, 0);
    if (anchorRef.current === null && first) {
      holdsStartRef.current = true;
      anchorRef.current = {
        artworkId: first.id,
        section: sectionAt(stateRef.current, 0),
        position: 0,
        fraction: 0,
        keptAt: START_SHARE,
      };
    }
  }, [anchorRef]);

  const rescan = useScans(stateRef, update, reload, followSnapshot, holdStart);

  return {
    state,
    filters,
    reload,
    showPositions: shownBatches.showPositions,
    loadAhead: shownBatches.loadAhead,
    restart,
    regroup,
    returnTo,
    favoriteChanged,
    savedSearchesChanged,
    artworkEdited,
    /** What filters are called now, as far as they were on the wall before. */
    namedNow: filterNames.now,
    rescan,
  };
}
