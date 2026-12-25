import {
  useCallback,
  type Dispatch,
  type RefObject,
  type SetStateAction,
} from "react";
import { flushSync } from "react-dom";
import {
  detourShift,
  easeGlide,
  glideDuration,
  glideKeyframes,
  planDetour,
  type Detour,
} from "@/features/wall/lib/glidePlan";
import type { Hang } from "@/features/wall/lib/hang";
import type { WallScroll } from "./useWallScroll";

/** Groups of artworks, from the first to the last. */
type GroupRange = [first: number, last: number];

/** What the wall shows on a glide. */
export interface Passing {
  /** The middle of the way that is left out. */
  detour: Detour | null;
  /** The groups on the way. They hang there from the start, because a picture that is
   * new on the page is empty at first. */
  groups: GroupRange[];
}

/** What a glide moves between, from the wall's start. */
interface GlideTarget {
  hang: Hang;
  scroller: HTMLElement;
  /** Where the wall is now, and where the glide ends. */
  from: number;
  to: number;
  /** The artwork the glide arrives at, which the map's marker leads with. */
  position: number;
  screen: number;
  /** Move the wall itself frame by frame until this opens. */
  zoomed?: Promise<unknown>;
  /** Rest at the end for real, and stand still when the user takes over on the way. */
  settle?: boolean;
}

/** A glide along the wall that is under way. */
export interface Glide {
  hang: Hang;
  position: number;
  /** Where a glide that rests at a place on the wall ends. */
  x?: number;
  cancel: () => void;
  stop: () => void;
  finish: () => void;
}

// What a glide moves: the wall as its plaster and all that hangs on it, but not the light
// between them, which stays where it is in the room.
const MOVES = ".wall-run-plaster, .wall-run-art";

/**
 * Stand still as soon as the user scrolls or presses anything on the way, so that their
 * own scrolling takes over from where the wall is. Returns a clean-up function.
 */
function holdStill(stop: () => void): () => void {
  const yieldToUser = (event: Event) => {
    if (event.type !== "keydown" || !(event as KeyboardEvent).repeat) {
      stop();
    }
  };
  window.addEventListener("wheel", yieldToUser, { capture: true, passive: true });
  window.addEventListener("pointerdown", yieldToUser, { capture: true });
  window.addEventListener("keydown", yieldToUser, { capture: true });
  return () => {
    window.removeEventListener("wheel", yieldToUser, { capture: true });
    window.removeEventListener("pointerdown", yieldToUser, { capture: true });
    window.removeEventListener("keydown", yieldToUser, { capture: true });
  };
}

interface GlideAlongParts {
  scrollRef: RefObject<WallScroll>;
  glideRef: RefObject<Glide | null>;
  setPassing: Dispatch<SetStateAction<Passing | null>>;
  setPlasterShift: Dispatch<SetStateAction<number>>;
}

/**
 * The way of a glide along the wall, shared by a trip to a work and a glide to a place
 * on it. The browser moves the wall by itself, so that it goes on evenly while the page
 * decodes pictures; the page tells what passes on the way.
 */
export function useGlideAlong({
  scrollRef,
  glideRef,
  setPassing,
  setPlasterShift,
}: GlideAlongParts) {
  return useCallback(
    ({
      hang,
      scroller,
      from,
      to,
      position,
      screen,
      zoomed,
      settle,
    }: GlideTarget): Promise<void> => {
      const { position: marker } = scrollRef.current;
      const detour = planDetour(hang, from, to, screen);
      /** The groups from a screen, or a place on the wall, to another one. */
      const groupsIn = (...ends: number[]): GroupRange => [
        hang.groupAtX(Math.min(...ends)),
        hang.groupAtX(Math.max(...ends)),
      ];
      const leaving = [from, from + screen];
      const arriving = [to, to + screen];
      const last = groupsIn(...arriving, ...(detour ? [detour.join] : leaving));
      // What hangs after the join is this far from where it belongs, until the end.
      const shift = detour ? detourShift(detour) : 0;
      const distance = to + shift - from;
      const firstMarked = marker.get();

      return new Promise<void>((resolve) => {
        let motions: Animation[] = [];
        let frame = 0;
        let release: (() => void) | undefined;
        /** The share of the way that the wall has gone. */
        const gone = () =>
          easeGlide(motions[0]?.effect?.getComputedTiming().progress ?? 0);
        const shownX = () => from + distance * gone();
        /** Of the two parts on the screen, whether the one that it arrives in has most. */
        const isBeyond = () =>
          detour !== null &&
          detour.ahead * (shownX() + screen / 2 - detour.leave) > 0;
        const wallX = () => (isBeyond() ? shownX() - shift : shownX());
        const over = () => {
          cancelAnimationFrame(frame);
          release?.();
          marker.lead(null);
          resolve();
        };
        const cancel = () => {
          over();
          glideRef.current = null;
          motions.forEach((motion) => motion.cancel());
        };
        /** Hang everything where it belongs, and scroll to there, in the moment that the
         * motion is taken away. */
        const rest = (x: number, beyond: boolean) => {
          over();
          flushSync(() => {
            setPassing(null);
            setPlasterShift((before) => before + (beyond ? shift : 0));
            scrollRef.current.moveTo(x);
          });
          cancel();
        };
        /** Stand still at the end. The artwork opens now, which takes the wall away, so
         * hanging it all again would only hold up the zoom. */
        const arrive = () => {
          over();
          scrollRef.current.passBy(to);
        };
        const duration = glideDuration(distance, screen);
        const started = performance.now();
        /** Whether the page moves the wall itself, frame by frame. */
        let stepping = zoomed !== undefined;
        const step = () => {
          const time = Math.min(duration, performance.now() - started);
          motions.forEach((motion) => {
            motion.currentTime = time;
          });
        };
        const follow = () => {
          if (stepping) {
            step();
          }
          if (gone() === 1) {
            if (settle) {
              // Rest where the glide ends, for real, as finish() does.
              rest(to, true);
            } else {
              arrive();
            }
            return;
          }
          // The map goes all the way, and not only along what is shown.
          const x = wallX();
          marker.lead(
            detour
              ? Math.round(firstMarked + (position - firstMarked) * gone())
              : hang.anchorAt(x).position,
          );
          scrollRef.current.passBy(x);
          frame = requestAnimationFrame(follow);
        };
        const glide: Glide = {
          hang,
          position,
          x: settle ? to : undefined,
          cancel,
          stop: () => rest(wallX(), isBeyond()),
          finish: () => rest(to, true),
        };
        glideRef.current = glide;
        // All that passes hangs there before the browser starts to move the wall.
        flushSync(() =>
          setPassing({
            detour,
            groups: detour ? [groupsIn(...leaving, detour.leave), last] : [last],
          }),
        );
        motions = [...scroller.querySelectorAll(MOVES)].map((moved) =>
          moved.animate(glideKeyframes(distance), { duration, fill: "both" }),
        );
        if (zoomed) {
          // Safari leaves the wall empty where a motion that starts during the zoom gets
          // to. Until the zoom has ended, the page moves it along the same way.
          motions.forEach((motion) => motion.pause());
          void zoomed.then(() => {
            if (glideRef.current !== glide) {
              return;
            }
            step();
            stepping = false;
            // At its end it stays as it is, because playing would start it again.
            if (gone() < 1) {
              motions.forEach((motion) => motion.play());
            }
          });
        }
        if (settle) {
          // The wall stays where the glide ends, so the user's own scrolling takes over.
          release = holdStill(() => glide.stop());
        }
        frame = requestAnimationFrame(follow);
      });
    },
    [glideRef, scrollRef, setPassing, setPlasterShift],
  );
}
