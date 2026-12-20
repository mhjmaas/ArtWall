export const VIRTUALIZATION_THRESHOLD = 96;
export const DESKTOP_ROW_SIZE = 4;
export const DESKTOP_GAP = 24;
export const MOBILE_GAP = 12;
export const CARD_COPY_HEIGHT = 112;

export interface RowRange {
  start: number;
  end: number;
}

export function chunkItems<T>(items: readonly T[], size: number): T[][] {
  const chunks: T[][] = [];
  for (let index = 0; index < items.length; index += size) {
    chunks.push(items.slice(index, index + size));
  }
  return chunks;
}

export function mobileColumns(width: number): number {
  return width < 480 ? 2 : 3;
}

export function desktopCardWidth(wallWidth: number): number {
  return Math.min(340, Math.max(240, wallWidth * 0.28));
}

export function virtualCardHeight(cardWidth: number): number {
  return Math.ceil((cardWidth * 3) / 4 + CARD_COPY_HEIGHT + 2);
}

export function isNearScrollEdge(
  element: HTMLElement,
  threshold: number,
): boolean {
  return (
    element.scrollWidth > element.clientWidth &&
    element.scrollLeft + element.clientWidth >= element.scrollWidth - threshold
  );
}

export function scrollHorizontally(element: HTMLElement, key: string): boolean {
  if (
    (key !== "ArrowLeft" && key !== "ArrowRight") ||
    element.scrollWidth <= element.clientWidth
  ) {
    return false;
  }
  element.scrollLeft += (key === "ArrowRight" ? 1 : -1) * element.clientWidth;
  return true;
}

export function visibleRowRange(
  scrollY: number,
  viewportHeight: number,
  wallTop: number,
  rowCount: number,
  rowHeight: number,
  overscan = 2,
): RowRange {
  if (rowCount === 0 || rowHeight <= 0) {
    return { start: 0, end: 0 };
  }
  const first = Math.floor((scrollY - wallTop) / rowHeight) - overscan;
  const last =
    Math.ceil((scrollY + viewportHeight - wallTop) / rowHeight) + overscan;
  const start = Math.min(rowCount, Math.max(0, first));
  const end = Math.min(rowCount, Math.max(start, last));
  return { start, end };
}
