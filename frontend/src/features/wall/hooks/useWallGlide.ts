import {
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
  type Ref,
} from "react";
import { flushSync } from "react-dom";
import { planGlide, type GlideLeg } from "@/features/wall/lib/glidePlan";
import type { WallScroll } from "./useWallScroll";

export interface WallGlide {
  /** Glide along until an artwork is in the middle, unless all of it shows already.
   * Resolves once the wall stands still. */
  glideTo: (position: number) => Promise<void>;
  /** Stand still where the wall is now. */
  stop: () => void;
}

/** Groups of artworks, from the first to the last. */
export type GroupRange = [first: number, last: number];

/**
 * Let the page above glide the wall along to an artwork. Returns the groups where the
 * wall is about to come out further on. They hang before that, because a picture that
 * is new on the page is empty at first.
 */
export function useWallGlide(
  scroll: WallScroll,
  ref: Ref<WallGlide>,
): GroupRange | null {
  const [soon, setSoon] = useState<GroupRange | null>(null);
  // The wall slides along behind its run on the way, which renders it again.
  const scrollRef = useRef(scroll);
  scrollRef.current = scroll;
  const stopRef = useRef<(() => void) | null>(null);
  const stop = () => stopRef.current?.();

  const goTo = (x: number) => {
    const { scroller, origin } = scrollRef.current;
    if (scroller) {
      scroller.scrollLeft = x - origin;
    }
  };

  /** Go along one stretch, and tell whether nothing stopped it. */
  const goAlong = ({ from, to, duration, ease }: GlideLeg) =>
    new Promise<boolean>((resolve) => {
      // From now and not from the next frame, so that the wall does not stand still for
      // a frame between two stretches.
      const started = performance.now();
      let frame = 0;
      const end = (whole: boolean) => {
        cancelAnimationFrame(frame);
        stopRef.current = null;
        resolve(whole);
      };
      const step = (now: number) => {
        const time = Math.min(1, Math.max(0, now - started) / duration);
        const x = from + (to - from) * ease(time);
        // The last pixel takes a while, in which nothing seems to happen.
        if (Math.abs(to - x) >= 1) {
          goTo(x);
          frame = requestAnimationFrame(step);
        } else {
          goTo(to);
          end(true);
        }
      };
      stopRef.current = () => end(false);
      frame = requestAnimationFrame(step);
    });

  const glideTo = async (position: number) => {
    stop();
    const { hang, scroller, origin } = scrollRef.current;
    if (!hang || !scroller || position >= hang.count) {
      return;
    }
    const screen = scroller.clientWidth;
    const from = origin + scroller.scrollLeft;
    const { x: left, width } = hang.placeOf(position);
    if (left >= from && left + width <= from + screen) {
      return;
    }
    const middle = left + width / 2 - screen / 2;
    const to = Math.min(Math.max(0, middle), hang.width - screen);
    if (to === from) {
      return;
    }
    const [first, second] = planGlide(from, to, screen);
    if (!second) {
      await goAlong(first);
      return;
    }
    const start = Math.min(second.from, second.to);
    const end = Math.max(second.from, second.to) + screen;
    setSoon([hang.groupAtX(start), hang.groupAtX(end)]);
    if (await goAlong(first)) {
      flushSync(() => scrollRef.current.moveTo(second.from));
      await goAlong(second);
    }
    setSoon(null);
  };

  useImperativeHandle(ref, () => ({ glideTo, stop }), []);
  useEffect(() => stop, []);
  return soon;
}
