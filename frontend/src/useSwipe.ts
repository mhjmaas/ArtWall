import { useRef, type TouchEvent } from "react";

const MIN_DISTANCE = 50;
// Browsers go back and forward with a swipe from the edge of the screen.
const SCREEN_EDGE = 32;

export interface SwipeHandlers {
  onTouchStart: (event: TouchEvent) => void;
  onTouchEnd: (event: TouchEvent) => void;
}

/**
 * Notice a sideways swipe of one finger. It only watches, so scrolling, zooming,
 * and the browser's own gestures keep working.
 */
export function useSwipe(
  onSwipe: (direction: "left" | "right") => void,
): SwipeHandlers {
  const startRef = useRef<{ x: number; y: number } | null>(null);
  return {
    onTouchStart: ({ touches }) => {
      const { clientX: x, clientY: y } = touches[0];
      const zoomed = (window.visualViewport?.scale ?? 1) > 1.01;
      const atEdge = x < SCREEN_EDGE || x > window.innerWidth - SCREEN_EDGE;
      startRef.current =
        touches.length > 1 || zoomed || atEdge ? null : { x, y };
    },
    onTouchEnd: ({ changedTouches }) => {
      const start = startRef.current;
      startRef.current = null;
      if (!start) {
        return;
      }
      const x = changedTouches[0].clientX - start.x;
      const y = changedTouches[0].clientY - start.y;
      if (Math.abs(x) >= MIN_DISTANCE && Math.abs(x) > 2 * Math.abs(y)) {
        onSwipe(x < 0 ? "left" : "right");
      }
    },
  };
}
