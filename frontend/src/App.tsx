import { useCallback, useEffect, useRef, useState } from "react";
import {
  errorMessage,
  request,
  type Artwork,
  type ArtworkPage,
  type RescanPage,
} from "./api";

const PAGE_SIZE = 48;

interface WallState {
  items: Artwork[];
  offset: number;
  total: number;
  hasMore: boolean;
  loading: boolean;
  scanStatus: string;
  error: string | null;
}

const initialState: WallState = {
  items: [],
  offset: 0,
  total: 0,
  hasMore: false,
  loading: false,
  scanStatus: "Loading catalog…",
  error: null,
};

const primaryButtonClasses =
  "flex-none cursor-pointer border border-accent bg-accent px-3 py-2.5 text-[0.85rem] font-semibold text-ground transition-colors hover:border-ink hover:bg-ink focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent disabled:cursor-wait disabled:opacity-[0.55] sm:px-[1.0625rem] sm:py-[0.6875rem] sm:text-base";

const secondaryButtonClasses =
  "flex-none cursor-pointer border border-line bg-transparent px-4 py-3 font-semibold text-ink transition-colors hover:border-accent hover:bg-surface hover:text-accent focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent disabled:cursor-wait disabled:opacity-[0.55]";

function ArtworkCard({ artwork }: { artwork: Artwork }) {
  const [imageStatus, setImageStatus] = useState<"loading" | "loaded" | "error">(
    "loading",
  );

  let placeholderText = "";
  if (imageStatus === "loading") {
    placeholderText = "Preview loading";
  } else if (imageStatus === "error") {
    placeholderText = "Preview unavailable";
  }

  return (
    <article
      className={`art-card min-w-0 overflow-hidden border border-line bg-surface shadow-[0_14px_28px_rgba(0,0,0,0.16)] ${imageStatus === "error" ? "has-error" : ""}`}
      data-artwork-id={artwork.id}
    >
      <div className="artwork-frame relative aspect-[4/3] overflow-hidden bg-frame">
        <div
          className={`placeholder absolute inset-0 grid place-items-center p-5 text-center text-[0.9rem] ${imageStatus === "error" ? "text-ink" : "text-muted"}`}
        >
          {placeholderText}
        </div>
        <img
          src={artwork.thumbnail_url}
          alt={artwork.title}
          loading="lazy"
          decoding="async"
          className={`absolute inset-0 h-full w-full object-contain transition-opacity duration-200 ease-out motion-reduce:transition-none ${imageStatus === "loaded" ? "is-loaded opacity-100" : "opacity-0"}`}
          onLoad={() => setImageStatus("loaded")}
          onError={() => setImageStatus("error")}
        />
      </div>
      <div className="card-copy p-3 sm:px-[1.0625rem] sm:py-4 sm:pb-[1.125rem]">
        <h2 className="m-0 text-[1.05rem] font-semibold tracking-[-0.015em] [overflow-wrap:anywhere]">
          {artwork.title}
        </h2>
        <p className="mt-2 text-[0.82rem] leading-[1.45] text-muted [overflow-wrap:anywhere]">
          {artwork.relative_path}
        </p>
      </div>
    </article>
  );
}

export default function App() {
  const [state, setState] = useState<WallState>(initialState);
  const loadingRef = useRef(false);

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

  const fetchFirstPage = useCallback(async () => {
    const payload = await request<ArtworkPage>(
      `/api/art?limit=${PAGE_SIZE}&offset=0`,
    );
    showPage(payload);
    if (payload.error) {
      setState((previous) => ({
        ...previous,
        error: payload.error ?? null,
      }));
    }
    return payload;
  }, [showPage]);

  const loadFirstPage = useCallback(async () => {
    setLoading(true);
    try {
      const payload = await fetchFirstPage();
      setState((previous) => ({
        ...previous,
        scanStatus: `Scan complete — ${payload.total} ${payload.total === 1 ? "artwork" : "artworks"}`,
      }));
    } catch (error) {
      setState((previous) => ({
        ...previous,
        scanStatus: "Catalog unavailable",
        error: `The catalog could not be loaded. ${errorMessage(error)}`,
      }));
    } finally {
      setLoading(false);
    }
  }, [fetchFirstPage, setLoading]);

  const loadMore = useCallback(async () => {
    if (loadingRef.current || !state.hasMore) {
      return;
    }

    setLoading(true);
    try {
      const payload = await request<ArtworkPage>(
        `/api/art?limit=${PAGE_SIZE}&offset=${state.offset}`,
      );
      showPage(payload, true);
    } catch (error) {
      setState((previous) => ({
        ...previous,
        error: `More artwork could not be loaded. ${errorMessage(error)}`,
      }));
    } finally {
      setLoading(false);
    }
  }, [setLoading, showPage, state.hasMore, state.offset]);

  const rescan = useCallback(async () => {
    if (loadingRef.current) {
      return;
    }

    setLoading(true);
    setState((previous) => ({
      ...previous,
      scanStatus: "Scanning art root…",
      error: null,
    }));
    try {
      const payload = await request<RescanPage>("/api/rescan", {
        method: "POST",
      });
      await fetchFirstPage();
      setState((previous) => ({
        ...previous,
        scanStatus: `Scan complete — ${payload.count} ${payload.count === 1 ? "artwork" : "artworks"}`,
      }));
    } catch (error) {
      setState((previous) => ({
        ...previous,
        scanStatus: "Scan failed",
        error: `The scan could not be completed. ${errorMessage(error)}`,
      }));
    } finally {
      setLoading(false);
    }
  }, [fetchFirstPage, setLoading]);

  useEffect(() => {
    void loadFirstPage();
  }, [loadFirstPage]);

  const countLabel = `${state.total} ${state.total === 1 ? "artwork" : "artworks"}`;

  return (
    <div className="min-h-screen bg-ground text-ink">
      <header className="mx-auto flex w-full max-w-[90rem] items-start justify-between gap-6 px-3.5 pb-[1.375rem] pt-7 sm:items-end sm:px-6 sm:pb-7 sm:pt-10">
        <div>
          <h1 className="m-0 text-[clamp(2.5rem,7vw,5rem)] font-semibold leading-[0.95] tracking-[-0.04em]">
            Artwall
          </h1>
          <p className="mt-3 text-base text-muted">Your local gallery</p>
        </div>
        <button
          id="rescan"
          className={primaryButtonClasses}
          type="button"
          onClick={() => void rescan()}
          disabled={state.loading}
        >
          Rescan art
        </button>
      </header>

      <main className="mx-auto w-full max-w-[90rem] px-3.5 sm:px-6">
        <div className="flex flex-col items-start gap-2 border-t border-line py-[1.125rem] sm:flex-row sm:items-baseline sm:justify-between sm:gap-5">
          <p
            id="scan-status"
            role="status"
            aria-live="polite"
            className="m-0 text-[0.95rem] text-muted"
          >
            {state.scanStatus}
          </p>
          <p
            id="catalog-count"
            className="m-0 flex-none text-[0.95rem] tabular-nums text-muted"
          >
            {countLabel}
          </p>
        </div>

        <section
          id="wall"
          className="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-6"
          aria-label="Artwork wall"
        >
          {state.items.map((artwork) => (
            <ArtworkCard key={artwork.id} artwork={artwork} />
          ))}
        </section>

        <p
          id="empty-state"
          className="my-7 border border-line p-[1.375rem] text-muted"
          hidden={state.loading || state.total !== 0}
        >
          No artwork found. Add images to the art root, then rescan.
        </p>
        <p
          id="wall-error"
          className="my-7 border border-accent p-[1.375rem] text-ink"
          role="alert"
          hidden={state.error === null}
        >
          {state.error}
        </p>
        <div className="flex justify-center py-8 pb-12">
          <button
            id="load-more"
            className={secondaryButtonClasses}
            type="button"
            onClick={() => void loadMore()}
            disabled={state.loading}
            hidden={!state.hasMore}
          >
            Load more artwork
          </button>
        </div>
      </main>
    </div>
  );
}
