import { useState } from "react";
import type { Artwork, CollectionOption } from "./api";
import FavoriteButton from "./FavoriteButton";
import { detailPath, isPlainLeftClick } from "./routing";
import WallFilters from "./WallFilters";
import type { FilterState, WallState } from "./wallState";

const primaryButtonClasses =
  "flex-none cursor-pointer border border-accent bg-accent px-3 py-2.5 text-[0.85rem] font-semibold text-ground transition-colors motion-reduce:transition-none hover:border-ink hover:bg-ink focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent disabled:cursor-wait disabled:opacity-[0.55] sm:px-[1.0625rem] sm:py-[0.6875rem] sm:text-base";

const secondaryButtonClasses =
  "flex-none cursor-pointer border border-line bg-transparent px-4 py-3 font-semibold text-ink transition-colors motion-reduce:transition-none hover:border-accent hover:bg-surface hover:text-accent focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent disabled:cursor-wait disabled:opacity-[0.55]";

type ImageStatus = "loading" | "loaded" | "error";

function ArtworkCard({
  artwork,
  onOpen,
  onFavoriteChange,
}: {
  artwork: Artwork;
  onOpen: (artworkId: string) => void;
  onFavoriteChange: (artwork: Artwork) => void;
}) {
  const [imageStatus, setImageStatus] = useState<ImageStatus>("loading");

  let placeholderText = "";
  if (imageStatus === "loading") {
    placeholderText = "Preview loading";
  } else if (imageStatus === "error") {
    placeholderText = "Preview unavailable";
  }

  return (
    <article
      className={`art-card relative min-w-0 overflow-hidden border border-line bg-surface shadow-[0_14px_28px_rgba(0,0,0,0.16)] ${imageStatus === "error" ? "has-error" : ""}`}
      data-artwork-id={artwork.id}
    >
      <a
        href={detailPath(artwork.id)}
        className="block no-underline focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent"
        onClick={(event) => {
          if (isPlainLeftClick(event)) {
            event.preventDefault();
            onOpen(artwork.id);
          }
        }}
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
      </a>
      <FavoriteButton
        artwork={artwork}
        onChange={onFavoriteChange}
        className="absolute right-2 top-2 z-10"
      />
    </article>
  );
}

interface ArtworkWallProps {
  state: WallState;
  filters: FilterState;
  onOpenDetail: (artworkId: string) => void;
  onRescan: () => void;
  onLoadMore: () => void;
  onQueryChange: (query: string) => void;
  onFolderToggle: (folder: string) => void;
  onCollectionToggle: (collection: CollectionOption) => void;
  onFavoritesToggle: () => void;
  onFavoriteChange: (artwork: Artwork) => void;
}

export default function ArtworkWall({
  state,
  filters,
  onOpenDetail,
  onRescan,
  onLoadMore,
  onQueryChange,
  onFolderToggle,
  onCollectionToggle,
  onFavoritesToggle,
  onFavoriteChange,
}: ArtworkWallProps) {
  const countLabel = `${state.total} ${state.total === 1 ? "artwork" : "artworks"}`;
  const hasActiveFilters =
    filters.query.length > 0 ||
    filters.selectedFolders.length > 0 ||
    filters.selectedCollections.length > 0 ||
    filters.favoritesOnly;
  const emptyMessage = hasActiveFilters
    ? "No artwork matches the current search and filters."
    : "No artwork found. Add images to the art root, then rescan.";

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
          onClick={onRescan}
          disabled={state.scanning || (state.loading && !state.filtering)}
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

        <WallFilters
          filters={filters}
          folderOptions={state.folderOptions}
          collectionOptions={state.collectionOptions}
          onQueryChange={onQueryChange}
          onFolderToggle={onFolderToggle}
          onCollectionToggle={onCollectionToggle}
          onFavoritesToggle={onFavoritesToggle}
        />

        <section
          id="wall"
          className="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-6"
          aria-label="Artwork wall"
          aria-busy={state.loading || state.scanning}
        >
          {state.items.map((artwork) => (
            <ArtworkCard
              key={`${artwork.id}:${artwork.thumbnail_url}`}
              artwork={artwork}
              onOpen={onOpenDetail}
              onFavoriteChange={onFavoriteChange}
            />
          ))}
        </section>

        <p
          id="empty-state"
          className="my-7 border border-line p-[1.375rem] text-muted"
          hidden={
            state.loading ||
            state.scanning ||
            state.total !== 0 ||
            state.error !== null
          }
        >
          {emptyMessage}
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
            onClick={onLoadMore}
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
