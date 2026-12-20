import { useEffect, useRef, useState } from "react";
import type { Artwork } from "./api";
import ArtworkCard from "./ArtworkCard";
import {
  DESKTOP_GAP,
  isNearScrollEdge,
  scrollHorizontally,
} from "./virtualLayout";

interface VirtualWallRowProps {
  artworks: Artwork[];
  rowIndex: number;
  cardWidth: number;
  cardHeight: number;
  hasMore: boolean;
  initialScrollLeft: number;
  onScrollLeftChange: (scrollLeft: number) => void;
  onOpenDetail: (artworkId: string) => void;
  onFavoriteChange: (artwork: Artwork) => void;
  onLoadMore: () => void;
}

export default function VirtualWallRow({
  artworks,
  rowIndex,
  cardWidth,
  cardHeight,
  hasMore,
  initialScrollLeft,
  onScrollLeftChange,
  onOpenDetail,
  onFavoriteChange,
  onLoadMore,
}: VirtualWallRowProps) {
  const rowRef = useRef<HTMLElement>(null);
  const [scrollLeft, setScrollLeft] = useState(initialScrollLeft);
  const [viewportWidth, setViewportWidth] = useState(0);
  const scrollWidth =
    artworks.length * cardWidth + Math.max(0, artworks.length - 1) * DESKTOP_GAP;

  useEffect(() => {
    const row = rowRef.current;
    if (!row) {
      return;
    }
    const update = () => setViewportWidth(row.clientWidth);
    update();
    const observer = new ResizeObserver(update);
    observer.observe(row);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const row = rowRef.current;
    if (!row) {
      return;
    }
    const restored = Math.min(
      initialScrollLeft,
      Math.max(0, row.scrollWidth - row.clientWidth),
    );
    row.scrollLeft = restored;
    setScrollLeft(restored);
  }, [initialScrollLeft]);

  const firstVisible = Math.max(
    0,
    Math.floor(scrollLeft / (cardWidth + DESKTOP_GAP)) - 1,
  );
  const lastVisible = viewportWidth
    ? Math.min(
        artworks.length,
        Math.ceil((scrollLeft + viewportWidth) / (cardWidth + DESKTOP_GAP)) + 2,
      )
    : artworks.length;

  const handleScroll = () => {
    const row = rowRef.current;
    const nextScrollLeft = row?.scrollLeft ?? 0;
    setScrollLeft(nextScrollLeft);
    onScrollLeftChange(nextScrollLeft);
    if (hasMore && row && isNearScrollEdge(row, 320)) {
      onLoadMore();
    }
  };

  return (
    <section
      ref={rowRef}
      className="virtual-wall-row"
      data-wall-row={rowIndex}
      aria-label={`Artwork row ${rowIndex + 1}`}
      onKeyDown={(event) => {
        if (scrollHorizontally(event.currentTarget, event.key)) {
          event.preventDefault();
        }
      }}
      onScroll={handleScroll}
      style={{ height: cardHeight }}
    >
      <div style={{ position: "relative", width: scrollWidth, height: cardHeight }}>
        {artworks.slice(firstVisible, lastVisible).map((artwork, offset) => {
          const index = firstVisible + offset;
          return (
            <div
              key={`${artwork.id}:${artwork.thumbnail_url}`}
              className="virtual-card"
              style={{
                position: "absolute",
                left: index * (cardWidth + DESKTOP_GAP),
                top: 0,
                width: cardWidth,
                height: cardHeight,
              }}
            >
              <ArtworkCard
                artwork={artwork}
                onOpen={onOpenDetail}
                onFavoriteChange={onFavoriteChange}
              />
            </div>
          );
        })}
      </div>
    </section>
  );
}
