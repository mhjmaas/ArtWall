import ArtworkCard from "./ArtworkCard";
import type { WallLayoutProps } from "./wallLayoutTypes";
import { useDesktopLayout } from "./useDesktopLayout";
import {
  chunkItems,
  DESKTOP_ROW_SIZE,
  isNearScrollEdge,
  scrollHorizontally,
} from "./virtualLayout";

export default function CompactWall({
  items,
  busy,
  hasMore,
  onOpenDetail,
  onFavoriteChange,
  onLoadMore,
}: WallLayoutProps) {
  const desktop = useDesktopLayout();

  if (!desktop) {
    return (
      <section
        id="wall"
        className="art-wall-grid"
        data-layout="vertical-grid"
        data-loaded-count={items.length}
        aria-label="Artwork wall"
        aria-busy={busy}
      >
        {items.map((artwork) => (
          <ArtworkCard
            key={`${artwork.id}:${artwork.thumbnail_url}`}
            artwork={artwork}
            onOpen={onOpenDetail}
            onFavoriteChange={onFavoriteChange}
          />
        ))}
      </section>
    );
  }

  const rows = chunkItems(items, DESKTOP_ROW_SIZE);
  return (
    <section
      id="wall"
      className="compact-wall-rows"
      data-layout="horizontal-rows"
      data-loaded-count={items.length}
      aria-label="Artwork wall"
      aria-busy={busy}
    >
      {rows.map((row, rowIndex) => {
        const firstId = row[0]?.id ?? "empty";
        return (
          <section
            key={firstId}
            className="compact-wall-row"
            data-wall-row={rowIndex}
            aria-label={`Artwork row ${rowIndex + 1}`}
            onScroll={(event) => {
              if (hasMore && isNearScrollEdge(event.currentTarget, 400)) {
                onLoadMore();
              }
            }}
            onKeyDown={(event) => {
              if (scrollHorizontally(event.currentTarget, event.key)) {
                event.preventDefault();
              }
            }}
          >
            {row.map((artwork) => (
              <ArtworkCard
                key={`${artwork.id}:${artwork.thumbnail_url}`}
                artwork={artwork}
                onOpen={onOpenDetail}
                onFavoriteChange={onFavoriteChange}
              />
            ))}
          </section>
        );
      })}
    </section>
  );
}
