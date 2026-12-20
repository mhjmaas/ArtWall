import { useLayoutEffect, useRef } from "react";

/**
 * Give the focus and the place on the page back once the metadata sources, which
 * covered the page, have closed. Returns what to call just before they open.
 */
export function useBehindSources(covered: boolean): () => void {
  const leftRef = useRef<{ focused: Element | null; top: number } | null>(null);
  useLayoutEffect(() => {
    if (covered) {
      window.scrollTo(0, 0);
      return;
    }
    const left = leftRef.current;
    leftRef.current = null;
    if (left) {
      window.scrollTo(0, left.top);
      if (left.focused instanceof HTMLElement) {
        left.focused.focus({ preventScroll: true });
      }
    }
  }, [covered]);
  return () => {
    leftRef.current = {
      focused: document.activeElement,
      top: window.scrollY,
    };
  };
}
