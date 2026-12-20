import { useState } from "react";
import type { CollectionOption } from "./api";
import WallFilters from "./WallFilters";
import type { FilterState } from "./wallState";

interface DetailFiltersProps {
  filters: FilterState;
  folderOptions: string[];
  collectionOptions: CollectionOption[];
  onQueryChange: (query: string) => void;
  onFolderToggle: (folder: string) => void;
  onCollectionToggle: (collection: CollectionOption) => void;
  onFavoritesToggle: () => void;
}

export default function DetailFilters({
  filters,
  folderOptions,
  collectionOptions,
  onQueryChange,
  onFolderToggle,
  onCollectionToggle,
  onFavoritesToggle,
}: DetailFiltersProps) {
  const [open, setOpen] = useState(false);

  return (
    <details
      className="mx-auto w-full max-w-[90rem] bg-ground px-3.5 pt-4 sm:px-6"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="cursor-pointer font-semibold text-ink focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent">
        Filter artwork
      </summary>
      {open ? (
        <WallFilters
          filters={filters}
          folderOptions={folderOptions}
          collectionOptions={collectionOptions}
          onQueryChange={onQueryChange}
          onFolderToggle={onFolderToggle}
          onCollectionToggle={onCollectionToggle}
          onFavoritesToggle={onFavoritesToggle}
        />
      ) : null}
    </details>
  );
}
