import { useCallback, useRef, useState } from "react";
import {
  errorMessage,
  requestArtworkPage,
  requestRescanPage,
  type Artwork,
  type ArtworkPage,
} from "./api";
import { useScanStatus } from "./useScanStatus";
import { artworkPageUrl } from "./wallRequest";
import {
  applyArtworkPage,
  applyFavoriteUpdate,
  initialFilters,
  initialWallState,
  type FilterState,
  type WallState,
} from "./wallState";

export function useWallData(detailId: string | null) {
  const [state, setState] = useState<WallState>(initialWallState);
  const [filters, setFilters] = useState<FilterState>(initialFilters);
  const filtersRef = useRef(filters);
  filtersRef.current = filters;
  const loadingRef = useRef(false);
  const filteringRef = useRef(false);
  const wallRequestRef = useRef(0);
  const wallAbortRef = useRef<AbortController | null>(null);

  const beginWallRequest = useCallback(() => {
    wallAbortRef.current?.abort();
    const controller = new AbortController();
    wallAbortRef.current = controller;
    return controller;
  }, []);

  const cancelWallRequests = useCallback(() => {
    wallRequestRef.current += 1;
    wallAbortRef.current?.abort();
    wallAbortRef.current = null;
    loadingRef.current = false;
    filteringRef.current = false;
  }, []);

  const invalidateWallRequests = useCallback(() => {
    cancelWallRequests();
    setState((previous) => ({
      ...previous,
      loading: false,
      filtering: false,
    }));
  }, [cancelWallRequests]);

  const setLoading = useCallback((loading: boolean) => {
    loadingRef.current = loading;
    if (!loading) {
      filteringRef.current = false;
    }
    setState((previous) => ({
      ...previous,
      loading,
      filtering: loading ? previous.filtering : false,
    }));
  }, []);

  const showPage = useCallback((payload: ArtworkPage, append = false) => {
    setState((previous) => applyArtworkPage(previous, payload, append));
  }, []);

  const fetchFirstPage = useCallback(
    (signal: AbortSignal) =>
      requestArtworkPage(artworkPageUrl(filters), { signal }),
    [filters],
  );

  const applyFirstPage = useCallback(
    (payload: ArtworkPage) => {
      showPage(payload);
      if (payload.error) {
        setState((previous) => ({
          ...previous,
          error: payload.error ?? null,
        }));
      }
    },
    [showPage],
  );

  const loadFirstPage = useCallback(async () => {
    const requestId = ++wallRequestRef.current;
    const controller = beginWallRequest();
    setLoading(true);
    try {
      const payload = await fetchFirstPage(controller.signal);
      if (requestId !== wallRequestRef.current) {
        return;
      }
      applyFirstPage(payload);
    } catch (error) {
      if (requestId !== wallRequestRef.current || controller.signal.aborted) {
        return;
      }
      setState((previous) => ({
        ...previous,
        scanStatus: "Catalog unavailable",
        error: `The catalog could not be loaded. ${errorMessage(error)}`,
      }));
    } finally {
      if (requestId === wallRequestRef.current) {
        setLoading(false);
      }
    }
  }, [applyFirstPage, beginWallRequest, fetchFirstPage, setLoading]);

  const loadFirstPageRef = useRef(loadFirstPage);
  loadFirstPageRef.current = loadFirstPage;

  const favoriteChanged = (updated: Artwork) => {
    const refresh = loadingRef.current || filteringRef.current;
    invalidateWallRequests();
    setState((previous) =>
      applyFavoriteUpdate(
        previous,
        updated,
        filtersRef.current.favoritesOnly,
      ),
    );
    if (refresh || filtersRef.current.favoritesOnly) {
      void loadFirstPageRef.current();
    }
  };

  const loadMore = useCallback(async () => {
    const cursor = state.nextCursor;
    if (
      loadingRef.current ||
      filteringRef.current ||
      !state.hasMore ||
      !cursor
    ) {
      return;
    }

    const requestId = ++wallRequestRef.current;
    const controller = beginWallRequest();
    setLoading(true);
    try {
      const payload = await requestArtworkPage(
        artworkPageUrl(filters, cursor),
        { signal: controller.signal },
      );
      if (requestId !== wallRequestRef.current) {
        return;
      }
      showPage(payload, true);
    } catch (error) {
      if (requestId !== wallRequestRef.current || controller.signal.aborted) {
        return;
      }
      setState((previous) => ({
        ...previous,
        error: `More artwork could not be loaded. ${errorMessage(error)}`,
      }));
    } finally {
      if (requestId === wallRequestRef.current) {
        setLoading(false);
      }
    }
  }, [
    beginWallRequest,
    filters,
    setLoading,
    showPage,
    state.hasMore,
    state.nextCursor,
  ]);

  const changeFilters = (
    next: FilterState,
    beforeReset?: () => void,
  ) => {
    invalidateWallRequests();
    beforeReset?.();
    filteringRef.current = true;
    setState((previous) => ({
      ...previous,
      items: [],
      offset: 0,
      nextCursor: null,
      total: 0,
      hasMore: false,
      loading: true,
      filtering: true,
      error: null,
    }));
    setFilters(next);
  };

  const { markCommitHandled, setCommitPaused } = useScanStatus(loadFirstPage, {
    detailId,
    onStatusChange: (update) =>
      setState((previous) => ({ ...previous, ...update })),
  });

  const rescan = useCallback(async () => {
    if (loadingRef.current && !filteringRef.current) {
      return;
    }
    if (filteringRef.current) {
      invalidateWallRequests();
    }

    setCommitPaused(true);
    const requestId = ++wallRequestRef.current;
    const controller = beginWallRequest();
    setLoading(true);
    setState((previous) => ({
      ...previous,
      scanStatus: "Scanning art root…",
      error: null,
    }));
    try {
      const payload = await requestRescanPage("/api/rescan", {
        method: "POST",
        signal: controller.signal,
      });
      if (requestId !== wallRequestRef.current) {
        return;
      }
      markCommitHandled(payload.committed_at);
      const firstPage = await fetchFirstPage(controller.signal);
      if (requestId !== wallRequestRef.current) {
        return;
      }
      applyFirstPage(firstPage);
      setState((previous) => ({
        ...previous,
        scanStatus: `Scan complete — ${payload.count} ${payload.count === 1 ? "artwork" : "artworks"}`,
      }));
    } catch (error) {
      if (requestId !== wallRequestRef.current || controller.signal.aborted) {
        return;
      }
      setState((previous) => ({
        ...previous,
        scanStatus: "Scan failed",
        error: `The scan could not be completed. ${errorMessage(error)}`,
      }));
    } finally {
      setCommitPaused(false);
      if (requestId === wallRequestRef.current) {
        setLoading(false);
      }
    }
  }, [
    applyFirstPage,
    beginWallRequest,
    fetchFirstPage,
    markCommitHandled,
    setCommitPaused,
    setLoading,
    invalidateWallRequests,
  ]);

  return {
    state,
    filters,
    cancelWallRequests,
    invalidateWallRequests,
    loadFirstPage,
    loadMore,
    changeFilters,
    favoriteChanged,
    rescan,
  };
}
