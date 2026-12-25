import { useLayoutEffect, type RefObject } from "react";
import { settling } from "@/lib/motion";

// As the form and the list of folders come.
const FROM_THE_RIGHT = "44px 0";

/**
 * Bring a picture that was just added from beside the form to its place, and its label
 * from the right. With reduced motion, both are simply there.
 */
export function useArrival(
  mainRef: RefObject<HTMLElement | null>,
  /** Where the picture hung before. Null when it was not just added. */
  from: DOMRect | null,
): void {
  useLayoutEffect(() => {
    const main = mainRef.current;
    if (!from || !main) {
      return;
    }
    // What had the focus is gone.
    main.focus({ preventScroll: true });
    const timing = settling("--duration-edit");
    const frame = main.querySelector(".detail-picture .framed-picture");
    if (!timing || !frame) {
      return;
    }
    const to = frame.getBoundingClientRect();
    frame.animate(
      {
        transformOrigin: ["0 0", "0 0"],
        transform: [
          `translate(${from.left - to.left}px, ${from.top - to.top}px) scale(${from.width / to.width}, ${from.height / to.height})`,
          "none",
        ],
      },
      timing,
    );
    main.querySelector(".detail-side")?.animate(
      { opacity: [0, 1], translate: [FROM_THE_RIGHT, "0 0"] },
      timing,
    );
    // Only as the page opens.
  }, []);
}
