import { useEffect, useState } from "react";
import type { CollectionOption } from "./api";
import ArtworkDetail from "./ArtworkDetail";
import ArtworkWall from "./ArtworkWall";
import DetailFilters from "./DetailFilters";
import {
  detailLocationFromPath,
  detailPath,
  type DetailLocation,
} from "./routing";
import { useWallData } from "./useWallData";
import {
  toggleCollection,
  toggleFavorites,
  toggleFolder,
} from "./wallRequest";
import type { FilterState } from "./wallState";

export default function App() {
  const [detailLocation, setDetailLocation] = useState<DetailLocation>(() =>
    detailLocationFromPath(window.location.pathname),
  );
  const detailId = detailLocation.artworkId;
  const {
    state,
    filters,
    cancelWallRequests,
    invalidateWallRequests,
    loadFirstPage,
    loadMore,
    changeFilters: resetWallFilters,
    favoriteChanged,
    rescan,
  } = useWallData(detailId);

  const showWall = () => {
    window.history.pushState(null, "", "/");
    setDetailLocation({ artworkId: null, error: null });
  };

  const openDetail = (artworkId: string) => {
    invalidateWallRequests();
    window.history.pushState(null, "", detailPath(artworkId));
    setDetailLocation({ artworkId, error: null });
  };

  const closeDetail = () => {
    invalidateWallRequests();
    showWall();
  };

  const changeFilters = (next: FilterState) => {
    resetWallFilters(next, detailId !== null ? showWall : undefined);
  };
  const queryChanged = (query: string) =>
    changeFilters({ ...filters, query });
  const folderToggled = (folder: string) =>
    changeFilters(toggleFolder(filters, folder));
  const collectionToggled = (collection: CollectionOption) =>
    changeFilters(toggleCollection(filters, collection));
  const favoritesToggled = () => changeFilters(toggleFavorites(filters));

  useEffect(() => {
    const handleLocationChange = () => {
      invalidateWallRequests();
      setDetailLocation(detailLocationFromPath(window.location.pathname));
    };
    window.addEventListener("popstate", handleLocationChange);
    return () => window.removeEventListener("popstate", handleLocationChange);
  }, [invalidateWallRequests]);

  useEffect(() => {
    if (detailLocation.error === null) {
      void loadFirstPage();
      return cancelWallRequests;
    }
    return undefined;
  }, [detailId, detailLocation.error, loadFirstPage, cancelWallRequests]);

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
      <>
        <DetailFilters
          filters={filters}
          folderOptions={state.folderOptions}
          collectionOptions={state.collectionOptions}
          onQueryChange={queryChanged}
          onFolderToggle={folderToggled}
          onCollectionToggle={collectionToggled}
          onFavoritesToggle={favoritesToggled}
        />
        <ArtworkDetail
          key={detailId}
          artworkId={detailId}
          onClose={closeDetail}
          onFavoriteChange={favoriteChanged}
        />
      </>
    );
  }

  return (
    <ArtworkWall
      state={state}
      filters={filters}
      onOpenDetail={openDetail}
      onRescan={() => void rescan()}
      onLoadMore={() => void loadMore()}
      onQueryChange={queryChanged}
      onFolderToggle={folderToggled}
      onCollectionToggle={collectionToggled}
      onFavoritesToggle={favoritesToggled}
      onFavoriteChange={favoriteChanged}
    />
  );
}
