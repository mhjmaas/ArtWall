import { useLayoutEffect, type RefObject } from "react";
import { measureHung, type HungPicture } from "@/lib/hungPicture";
import { settling, type MotionTiming } from "@/lib/motion";

// As the form and the list of folders come.
const FROM_THE_RIGHT = "44px 0";

/** Have the frame take another place and shape. Its picture keeps its own shape on the
 * way, so the mat around it goes off at the edges. All of it is in pixels and in step,
 * so that nothing of the frame is stretched. */
function moveFrame(
  frame: Element,
  from: HungPicture,
  to: HungPicture,
  timing: MotionTiming,
): void {
  const both = [from, to];
  frame.animate(
    {
      translate: both.map(
        ({ middle }) =>
          `${middle.x - to.middle.x}px ${middle.y - to.middle.y}px`,
      ),
      padding: both.map(({ edge }) => edge),
      // It takes as much room as at the end all the time, so it stays in the middle.
      margin: both.map(
        ({ frame: { width, height } }) =>
          `${(to.frame.height - height) / 2}px ${(to.frame.width - width) / 2}px`,
      ),
    },
    timing,
  );
  const opening = frame.querySelector(".picture-opening");
  opening?.animate(
    {
      width: both.map(({ opening: { width } }) => `${width}px`),
      height: both.map(({ opening: { height } }) => `${height}px`),
      backgroundColor: [from.ground, from.ground],
    },
    timing,
  );
  const picture = {
    width: both.map(({ picture: { width } }) => `${width}px`),
    height: both.map(({ picture: { height } }) => `${height}px`),
    margin: ["auto", "auto"],
  };
  for (const image of opening?.querySelectorAll("img") ?? []) {
    image.animate(picture, timing);
  }
  opening?.animate(
    { ...picture, boxShadow: both.map(({ shade }) => shade) },
    { ...timing, pseudoElement: "::after" },
  );
}

/**
 * Bring a picture that was just added from beside the form to its place, out of its mat
 * and in a frame of its own shape, and its label from the right. With reduced motion,
 * both are simply there.
 */
export function useArrival(
  mainRef: RefObject<HTMLElement | null>,
  /** How the picture hung before. Null when it was not just added. */
  from: HungPicture | null,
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
    const to = measureHung(frame);
    if (!timing || !frame || !to) {
      return;
    }
    moveFrame(frame, from, to, timing);
    main.querySelector(".detail-side")?.animate(
      { opacity: [0, 1], translate: [FROM_THE_RIGHT, "0 0"] },
      timing,
    );
    // Only as the page opens.
  }, []);
}
