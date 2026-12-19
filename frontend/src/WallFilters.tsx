import type { CollectionOption } from "./api";
import { sameCollection, type FilterState } from "./wallState";

interface WallFiltersProps {
  filters: FilterState;
  folderOptions: string[];
  collectionOptions: CollectionOption[];
  onQueryChange: (query: string) => void;
  onFolderToggle: (folder: string) => void;
  onCollectionToggle: (collection: CollectionOption) => void;
  onFavoritesToggle: () => void;
}

const labelClasses = "mb-2 block text-[0.82rem] leading-[1.45] text-muted";
const inputClasses =
  "w-full border border-line bg-surface px-3 py-2.5 text-ink placeholder:text-muted focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent";
const collectionSourceLabels: Record<string, string> = {
  sidecar: "Sidecar",
  "saved-search": "Saved search",
};

export default function WallFilters({
  filters,
  folderOptions,
  collectionOptions,
  onQueryChange,
  onFolderToggle,
  onCollectionToggle,
  onFavoritesToggle,
}: WallFiltersProps) {
  return (
    <section
      className="border-t border-line py-5"
      aria-label="Artwork filters"
    >
      <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div className="w-full max-w-xl">
          <label htmlFor="artwork-query" className={labelClasses}>
            Search artwork
          </label>
          <input
            id="artwork-query"
            type="search"
            value={filters.query}
            onChange={(event) => onQueryChange(event.target.value)}
            placeholder="Title, artist, or path"
            className={inputClasses}
          />
          <label className="mt-3 flex cursor-pointer items-center gap-2 text-[0.82rem] leading-[1.45] text-ink">
            <input
              type="checkbox"
              checked={filters.favoritesOnly}
              onChange={onFavoritesToggle}
              className="h-4 w-4 accent-accent"
            />
            <span>Favorites only</span>
          </label>
        </div>

        <fieldset className="min-w-0">
          <legend className={labelClasses}>Physical folders</legend>
          <div className="flex flex-wrap gap-x-4 gap-y-2">
            {folderOptions.map((folder) => (
              <label
                key={folder}
                className="flex cursor-pointer items-center gap-2 text-[0.82rem] leading-[1.45] text-ink"
              >
                <input
                  type="checkbox"
                  checked={filters.selectedFolders.includes(folder)}
                  onChange={() => onFolderToggle(folder)}
                  className="h-4 w-4 accent-accent"
                />
                <span>{folder}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset className="min-w-0">
          <legend className={labelClasses}>Collections</legend>
          <div className="flex flex-wrap gap-x-4 gap-y-2">
            {collectionOptions.map((collection) => {
              const sourceLabel =
                collectionSourceLabels[collection.source] ?? collection.source;
              const isSelected = filters.selectedCollections.some((selected) =>
                sameCollection(selected, collection),
              );
              return (
                <label
                  key={`${collection.source}:${collection.name}`}
                  className="flex cursor-pointer items-center gap-2 text-[0.82rem] leading-[1.45] text-ink"
                >
                  <input
                    type="checkbox"
                    checked={isSelected}
                    onChange={() => onCollectionToggle(collection)}
                    className="h-4 w-4 accent-accent"
                  />
                  <span>
                    {sourceLabel}: {collection.name}
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>
      </div>
    </section>
  );
}
