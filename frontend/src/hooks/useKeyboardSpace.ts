import { useEffect, useState, type CSSProperties, type RefObject } from "react";

interface KeyboardSpace extends CSSProperties {
  "--keyboard-height": string;
  "--visible-height": string;
}

// Browser bars come and go too, but are never this high.
const SMALLEST_KEYBOARD = 120;

/**
 * An on-screen keyboard covers the foot of the page, where the ledge is, without
 * making the page smaller. While it is there, these properties say how far the
 * ledge has to move up and how much of the page is left to see. The page is an
 * element as high as the window.
 */
export function useKeyboardSpace(
  active: boolean,
  pageRef: RefObject<HTMLElement | null>,
): KeyboardSpace | undefined {
  const [space, setSpace] = useState<KeyboardSpace>();

  useEffect(() => {
    const viewport = window.visualViewport;
    if (!active || !viewport) {
      return;
    }
    const measure = () => {
      const page = pageRef.current?.getBoundingClientRect();
      const zoomed = Math.abs(viewport.scale - 1) > 0.01;
      const open =
        page !== undefined &&
        !zoomed &&
        page.height - viewport.height > SMALLEST_KEYBOARD;
      const covered = open
        ? page.bottom - viewport.offsetTop - viewport.height
        : 0;
      setSpace(
        open
          ? {
              "--keyboard-height": `${Math.max(0, Math.round(covered))}px`,
              "--visible-height": `${Math.round(viewport.height)}px`,
            }
          : undefined,
      );
    };
    measure();
    viewport.addEventListener("resize", measure);
    viewport.addEventListener("scroll", measure);
    return () => {
      viewport.removeEventListener("resize", measure);
      viewport.removeEventListener("scroll", measure);
      setSpace(undefined);
    };
  }, [active, pageRef]);

  return space;
}
