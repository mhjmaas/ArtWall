import {
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
  type Ref,
} from "react";
import { flushSync } from "react-dom";
import {
  detourShift,
  easeGlide,
  glideDuration,
  planDetour,
  type Detour,
} from "@/features/wall/lib/glidePlan";
import type { WallScroll } from "./useWallScroll";

// What hangs just off the screen still throws its shadow on it.
const SHADOW = 60;

export interface WallGlide {
  /** Glide along until an artwork is in the middle, unless all of it shows already.
   * Resolves once the wall stands still. */
  glideTo: (position: number) => Promise<void>;
  /** Stand still where the wall is now. */
  stop: () => void;
  /** Go to the end of the glide at once. */
  finish: () => void;
}

/** Groups of artworks, from the first to the last. */
type GroupRange = [first: number, last: number];

/** What the wall shows on a glide. */
export interface Passing {
  /** The middle of the way that is left out, until the screen has passed it. */
  detour: Detour | null;
  /** The groups on the way. They hang there from the start, because a picture that is
   * new on the page is empty at first. */
  groups: GroupRange[];
}

interface Glide {
  cancel: () => void;
  stop: () => void;
  finish: () => void;
}

/** Let the page above glide the wall along to an artwork, and tell what passes. */
export function useWallGlide(
  scroll: WallScroll,
  ref: Ref<WallGlide>,
): Passing | null {
  const [passing, setPassing] = useState<Passing | null>(null);
  // The wall slides along behind its run on the way, which renders it again.
  const scrollRef = useRef(scroll);
  scrollRef.current = scroll;
  const glideRef = useRef<Glide | null>(null);

  /** Go to another part of the wall in one step, with what hangs there. */
  const change = (x: number, next: Passing | null) =>
    flushSync(() => {
      setPassing(next);
      scrollRef.current.moveTo(x);
    });

  const glideTo = async (position: number) => {
    glideRef.current?.stop();
    const { hang, scroller, origin, position: marker } = scrollRef.current;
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

    const detour = planDetour(hang, from, to, screen);
    /** The groups from a screen, or a place on the wall, to another one. */
    const groupsIn = (...ends: number[]): GroupRange => [
      hang.groupAtX(Math.min(...ends)),
      hang.groupAtX(Math.max(...ends)),
    ];
    const leaving = [from, from + screen];
    const arriving = [to, to + screen];
    const last = groupsIn(...arriving, ...(detour ? [detour.join] : leaving));
    // What the scroll is ahead of the wall by, until the join has passed.
    let shift = detour ? detourShift(detour) : 0;
    const end = to + shift;
    const distance = end - from;
    setPassing({
      detour,
      groups: detour ? [groupsIn(...leaving, detour.leave), last] : [last],
    });

    const firstMarked = marker.get();
    const duration = glideDuration(distance, screen);
    const started = performance.now();
    let x = from;
    const hasPassed = () =>
      detour !== null &&
      (detour.ahead > 0
        ? x > detour.leave + SHADOW
        : x + screen < detour.leave - SHADOW);
    /** Hang everything where it belongs, in the moment that only the end shows. */
    const passJoin = () => {
      x -= shift;
      shift = 0;
      change(x, { detour: null, groups: [last] });
    };

    await new Promise<void>((resolve) => {
      let frame = 0;
      const over = () => {
        cancelAnimationFrame(frame);
        glideRef.current = null;
        marker.lead(null);
        resolve();
      };
      const step = (now: number) => {
        const time = Math.min(1, Math.max(0, now - started) / duration);
        const share = easeGlide(time);
        x = from + distance * share - (end - to - shift);
        if (detour) {
          // The map goes all the way, and not only along what is shown.
          marker.lead(
            Math.round(firstMarked + (position - firstMarked) * share),
          );
        }
        if (shift !== 0 && hasPassed()) {
          passJoin();
        } else {
          const { scroller, origin } = scrollRef.current;
          if (scroller) {
            scroller.scrollLeft = x - origin;
          }
        }
        if (time < 1) {
          frame = requestAnimationFrame(step);
        } else {
          over();
          setPassing(null);
        }
      };
      glideRef.current = {
        cancel: over,
        stop: () => {
          over();
          // Of the two parts on the screen, the one with most of it stays.
          const beyond =
            detour !== null &&
            detour.ahead * (x + screen / 2 - detour.leave) > 0;
          change(beyond ? x - shift : x, null);
        },
        finish: () => {
          over();
          change(to, null);
        },
      };
      frame = requestAnimationFrame(step);
    });
  };

  useImperativeHandle(
    ref,
    () => ({
      glideTo,
      stop: () => glideRef.current?.stop(),
      finish: () => glideRef.current?.finish(),
    }),
    [],
  );
  useEffect(() => () => glideRef.current?.cancel(), []);
  return passing;
}
