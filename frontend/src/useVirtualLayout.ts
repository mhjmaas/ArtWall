import { useEffect, useState } from "react";
import { visibleRowRange, type RowRange } from "./virtualLayout";

export function useElementWidth(element: HTMLElement | null): number {
  const [width, setWidth] = useState(0);

  useEffect(() => {
    if (!element) {
      return;
    }
    const update = () => setWidth(element.getBoundingClientRect().width);
    update();
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, [element]);

  return width;
}

export function useVisibleRows(
  element: HTMLElement | null,
  rowCount: number,
  rowHeight: number,
): RowRange {
  // Scroll position is external state; mirror it for React rendering.
  const [range, setRange] = useState<RowRange>({
    start: 0,
    end: Math.min(rowCount, 4),
  });

  useEffect(() => {
    if (!element) {
      return;
    }
    const update = () => {
      const wallTop = element.getBoundingClientRect().top + window.scrollY;
      const next = visibleRowRange(
        window.scrollY,
        window.innerHeight,
        wallTop,
        rowCount,
        rowHeight,
      );
      setRange((previous) =>
        previous.start === next.start && previous.end === next.end
          ? previous
          : next,
      );
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, [element, rowCount, rowHeight]);

  return range;
}
