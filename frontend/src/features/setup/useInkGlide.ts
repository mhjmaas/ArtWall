import { useLayoutEffect, useRef, type RefObject } from "react";
import { settling } from "@/lib/motion";

/** Have the ink of the open row in the menu glide there from the row before it. The
 * ink itself is a part of the row, so it is always right without this. */
export function useInkGlide(
  listRef: RefObject<HTMLElement | null>,
  openId: string | null,
): void {
  const inkedRef = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    const before = inkedRef.current;
    const row =
      listRef.current?.querySelector<HTMLElement>("[data-open]") ?? null;
    inkedRef.current = row;
    const timing = settling("--duration-ink");
    if (before && row && before !== row && timing) {
      const way = before.offsetTop - row.offsetTop;
      row.animate([{ translate: `0 ${way}px` }, { translate: "0 0" }], {
        ...timing,
        pseudoElement: "::before",
      });
    }
  }, [openId]);
}
