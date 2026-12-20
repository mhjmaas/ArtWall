import { useRef, useState } from "react";
import ArtworkCard from "./ArtworkCard";
import VirtualWallRow from "./VirtualWallRow";
import {
  chunkItems,
  DESKTOP_GAP,
  DESKTOP_ROW_SIZE,
  desktopCardWidth,
  mobileColumns,
  MOBILE_GAP,
  virtualCardHeight,
} from "./virtualLayout";
import type { WallLayoutProps } from "./wallLayoutTypes";
import { useDesktopLayout } from "./useDesktopLayout";
import { useElementWidth, useVisibleRows } from "./useVirtualLayout";

export default function VirtualWall({
  items,
  busy,
  hasMore,
  onOpenDetail,
  onFavoriteChange,
  onLoadMore,
}: WallLayoutProps) {
  const [wallNode, setWallNode] = useState<HTMLElement | null>(null);
  const measuredWidth = useElementWidth(wallNode);
  const wallWidth = measuredWidth || 320;
  const desktop = useDesktopLayout();
  const scrollPositions = useRef(new Map<number, number>());

  const columns = mobileColumns(wallWidth);
  const mobileCardWidth =
    (wallWidth - MOBILE_GAP * (columns - 1)) / columns;
  const mobileCardHeight = virtualCardHeight(mobileCardWidth);
  const mobileRowCount = Math.ceil(items.length / columns);

  const rows = chunkItems(items, DESKTOP_ROW_SIZE);
  const desktopCardWidthValue = desktopCardWidth(wallWidth);
  const desktopCardHeight = virtualCardHeight(desktopCardWidthValue);

  const rowCount = desktop ? rows.length : mobileRowCount;
  const rowHeight = desktop
    ? desktopCardHeight + DESKTOP_GAP
    : mobileCardHeight + MOBILE_GAP;
  const range = useVisibleRows(wallNode, rowCount, rowHeight);
  const wallHeight = Math.max(0, rowCount * rowHeight - (desktop ? DESKTOP_GAP : MOBILE_GAP));

  if (desktop) {
    return (
      <section
        ref={setWallNode}
        id="wall"
        className="virtual-wall virtual-wall-rows"
        data-layout="horizontal-rows"
        data-loaded-count={items.length}
        aria-label="Artwork wall"
        aria-busy={busy}
        style={{ position: "relative", height: wallHeight }}
      >
        {rows.slice(range.start, range.end).map((row, offset) => {
          const rowIndex = range.start + offset;
          const firstId = row[0]?.id ?? "empty";
          return (
            <div
              key={firstId}
              style={{
                position: "absolute",
                top: rowIndex * rowHeight,
                left: 0,
                right: 0,
                height: desktopCardHeight,
              }}
            >
              <VirtualWallRow
                artworks={row}
                rowIndex={rowIndex}
                cardWidth={desktopCardWidthValue}
                cardHeight={desktopCardHeight}
                hasMore={hasMore}
                initialScrollLeft={scrollPositions.current.get(rowIndex) ?? 0}
                onScrollLeftChange={(scrollLeft) => {
                  scrollPositions.current.set(rowIndex, scrollLeft);
                }}
                onOpenDetail={onOpenDetail}
                onFavoriteChange={onFavoriteChange}
                onLoadMore={onLoadMore}
              />
            </div>
          );
        })}
      </section>
    );
  }

  const firstItem = range.start * columns;
  const visibleItems = items.slice(firstItem, range.end * columns);
  return (
    <section
      ref={setWallNode}
      id="wall"
      className="virtual-wall virtual-wall-grid"
      data-layout="vertical-grid"
      data-loaded-count={items.length}
      aria-label="Artwork wall"
      aria-busy={busy}
      style={{ position: "relative", height: wallHeight }}
    >
      {visibleItems.map((artwork, offset) => {
        const itemIndex = firstItem + offset;
        const row = Math.floor(itemIndex / columns);
        const column = itemIndex % columns;
        return (
          <div
            key={`${artwork.id}:${artwork.thumbnail_url}`}
            className="virtual-card"
            style={{
              position: "absolute",
              top: row * rowHeight,
              left: column * (mobileCardWidth + MOBILE_GAP),
              width: mobileCardWidth,
              height: mobileCardHeight,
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
    </section>
  );
}
