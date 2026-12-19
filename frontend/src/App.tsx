import { useCallback, useEffect, useRef, useState } from "react";
import ArtworkDetail from "./ArtworkDetail";
import ArtworkWall from "./ArtworkWall";
import {
  errorMessage,
  requestArtworkPage,
  requestRescanPage,
  type Artwork,
  type ArtworkPage,
} from "./api";
import {
  detailLocationFromPath,
  detailPath,
  type DetailLocation,
} from "./routing";
import {
  artworkPageUrl,
  toggleCollection,
  toggleFavorites,
  toggleFolder,
} from "./wallRequest";
import {
  applyArtworkPage,
  applyFavoriteUpdate,
  initialFilters,
  initialWallState,
  type FilterState,
  type WallState,
} from "./wallState";
import { useScanStatus } from "./useScanStatus";

export default function App() {
  const [state, setState] = useState<WallState>(initialWallState);
  const [filters, setFilters] = useState<FilterState>(initialFilters);
  const filtersRef = useRef(filters);
  filtersRef.current = filters;
  const [detailLocation, setDetailLocation] = useState<DetailLocation>(() =>
    detailLocationFromPath(window.location.pathname),
  );
  const detailId = detailLocation.artworkId;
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

  const invalidateWallRequests = useCallback(() => {
    wallRequestRef.current += 1;
    wallAbortRef.current?.abort();
    wallAbortRef.current = null;
    loadingRef.current = false;
    filteringRef.current = false;
    setState((previous) => ({
      ...previous,
      loading: false,
      filtering: false,
    }));
  }, []);

  const openDetail = (artworkId: string) => {
    invalidateWallRequests();
    window.history.pushState(null, "", detailPath(artworkId));
    setDetailLocation({ artworkId, error: null });
  };

  const closeDetail = () => {
    invalidateWallRequests();
    window.history.pushState(null, "", "/");
    setDetailLocation({ artworkId: null, error: null });
  };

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
      requestArtworkPage(artworkPageUrl(filters, 0), { signal }),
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
    if (loadingRef.current || filteringRef.current || !state.hasMore) {
      return;
    }

    const requestId = ++wallRequestRef.current;
    const controller = beginWallRequest();
    setLoading(true);
    try {
      const payload = await requestArtworkPage(
        artworkPageUrl(filters, state.offset),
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
  }, [beginWallRequest, filters, setLoading, showPage, state.hasMore, state.offset]);

  const changeFilters = (next: FilterState) => {
    invalidateWallRequests();
    if (detailId !== null) {
      window.history.pushState(null, "", "/");
      setDetailLocation({ artworkId: null, error: null });
    }
    filteringRef.current = true;
    setState((previous) => ({
      ...previous,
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
  }, [applyFirstPage, beginWallRequest, fetchFirstPage, markCommitHandled, setCommitPaused, setLoading]);

  useEffect(() => {
    const handleLocationChange = () => {
      invalidateWallRequests();
      setDetailLocation(detailLocationFromPath(window.location.pathname));
    };
    window.addEventListener("popstate", handleLocationChange);
    return () => window.removeEventListener("popstate", handleLocationChange);
  }, [invalidateWallRequests]);

  useEffect(() => {
    if (detailId !== null || detailLocation.error !== null) {
      return;
    }
    void loadFirstPage();
    return () => {
      wallRequestRef.current += 1;
      wallAbortRef.current?.abort();
      loadingRef.current = false;
    };
  }, [detailId, detailLocation.error, loadFirstPage]);

  if (detailLocation.error !== null) {
    return (
      <div className="min-h-screen bg-ground text-ink">
        <header className="mx-auto flex w-full max-w-[90rem] items-center justify-between gap-6 px-3.5 py-7 sm:px-6 sm:py-10">
          <a
            href="/"
            className="text-[0.95rem] font-semibold text-ink underline decoration-line underline-offset-4 transition-colors motion-reduce:transition-none hover:text-accent focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent"
          >
            Back to wall
          </a>
        </header>
        <main className="mx-auto w-full max-w-[90rem] px-3.5 sm:px-6">
          <p role="alert" className="border border-accent p-6 text-ink">
            {detailLocation.error}
          </p>
        </main>
      </div>
    );
  }

  if (detailId !== null) {
    return (
      <ArtworkDetail
        key={detailId}
        artworkId={detailId}
        onClose={closeDetail}
        onFavoriteChange={favoriteChanged}
      />
    );
  }

  return (
    <ArtworkWall
      state={state}
      filters={filters}
      onOpenDetail={openDetail}
      onRescan={() => void rescan()}
      onLoadMore={() => void loadMore()}
      onQueryChange={(query) => changeFilters({ ...filters, query })}
      onFolderToggle={(folder) => changeFilters(toggleFolder(filters, folder))}
      onCollectionToggle={(collection) => changeFilters(toggleCollection(filters, collection))}
      onFavoritesToggle={() => changeFilters(toggleFavorites(filters))}
      onFavoriteChange={favoriteChanged}
    />
  );
}
