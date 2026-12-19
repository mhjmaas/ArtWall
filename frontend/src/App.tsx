import { useCallback, useEffect, useRef, useState } from "react";
import ArtworkDetail from "./ArtworkDetail";
import ArtworkWall, { type WallState } from "./ArtworkWall";
import {
  errorMessage,
  requestArtworkPage,
  requestRescanPage,
  type ArtworkPage,
} from "./api";
import {
  detailLocationFromPath,
  detailPath,
  type DetailLocation,
} from "./routing";

const PAGE_SIZE = 48;

const initialState: WallState = {
  items: [],
  offset: 0,
  total: 0,
  hasMore: false,
  loading: false,
  scanStatus: "Loading catalog…",
  error: null,
};

export default function App() {
  const [state, setState] = useState<WallState>(initialState);
  const [detailLocation, setDetailLocation] = useState<DetailLocation>(() =>
    detailLocationFromPath(window.location.pathname),
  );
  const detailId = detailLocation.artworkId;
  const loadingRef = useRef(false);
  const wallRequestRef = useRef(0);

  const invalidateWallRequests = useCallback(() => {
    wallRequestRef.current += 1;
    loadingRef.current = false;
    setState((previous) => ({ ...previous, loading: false }));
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
    setState((previous) => ({ ...previous, loading }));
  }, []);

  const showPage = useCallback((payload: ArtworkPage, append = false) => {
    setState((previous) => ({
      ...previous,
      items: append ? [...previous.items, ...payload.items] : payload.items,
      offset: payload.offset + payload.items.length,
      total: payload.total,
      hasMore: payload.has_more,
      error: null,
    }));
  }, []);

  const fetchFirstPage = useCallback(
    () => requestArtworkPage(`/api/art?limit=${PAGE_SIZE}&offset=0`),
    [],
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
    setLoading(true);
    try {
      const payload = await fetchFirstPage();
      if (requestId !== wallRequestRef.current) {
        return;
      }
      applyFirstPage(payload);
      setState((previous) => ({
        ...previous,
        scanStatus: `Scan complete — ${payload.total} ${payload.total === 1 ? "artwork" : "artworks"}`,
      }));
    } catch (error) {
      if (requestId !== wallRequestRef.current) {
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
  }, [applyFirstPage, fetchFirstPage, setLoading]);

  const loadMore = useCallback(async () => {
    if (loadingRef.current || !state.hasMore) {
      return;
    }

    const requestId = ++wallRequestRef.current;
    setLoading(true);
    try {
      const payload = await requestArtworkPage(
        `/api/art?limit=${PAGE_SIZE}&offset=${state.offset}`,
      );
      if (requestId !== wallRequestRef.current) {
        return;
      }
      showPage(payload, true);
    } catch (error) {
      if (requestId !== wallRequestRef.current) {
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
  }, [setLoading, showPage, state.hasMore, state.offset]);

  const rescan = useCallback(async () => {
    if (loadingRef.current) {
      return;
    }

    const requestId = ++wallRequestRef.current;
    setLoading(true);
    setState((previous) => ({
      ...previous,
      scanStatus: "Scanning art root…",
      error: null,
    }));
    try {
      const payload = await requestRescanPage("/api/rescan", {
        method: "POST",
      });
      if (requestId !== wallRequestRef.current) {
        return;
      }
      const firstPage = await fetchFirstPage();
      if (requestId !== wallRequestRef.current) {
        return;
      }
      applyFirstPage(firstPage);
      setState((previous) => ({
        ...previous,
        scanStatus: `Scan complete — ${payload.count} ${payload.count === 1 ? "artwork" : "artworks"}`,
      }));
    } catch (error) {
      if (requestId !== wallRequestRef.current) {
        return;
      }
      setState((previous) => ({
        ...previous,
        scanStatus: "Scan failed",
        error: `The scan could not be completed. ${errorMessage(error)}`,
      }));
    } finally {
      if (requestId === wallRequestRef.current) {
        setLoading(false);
      }
    }
  }, [applyFirstPage, fetchFirstPage, setLoading]);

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
      />
    );
  }

  return (
    <ArtworkWall
      state={state}
      onOpenDetail={openDetail}
      onRescan={() => void rescan()}
      onLoadMore={() => void loadMore()}
    />
  );
}
