import {
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
  type Ref,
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
import { stopOf, type Hang } from "@/features/wall/lib/hang";
import type { WallScroll } from "./useWallScroll";

export interface WallGlide {
  /** Glide along until an artwork is in the middle, unless all of it shows already.
   * Resolves once the wall stands still. It may start before a zoom has ended, which
   * then resolves the second one. */
  glideTo: (position: number, zoomed?: Promise<unknown>) => Promise<void>;
  /** Glide back to the start of the wall. Resolves once it rests there. */
  glideHome: () => Promise<void>;
  /** Glide to where the map leads for an artwork. Resolves once the wall rests. */
  glideAlong: (position: number) => Promise<void>;
  /** Stand still where the wall is now, or at the end when it has glided there. */
  stop: () => void;
  /** Go to the end of the glide at once. */
  finish: () => void;
}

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

/** Where a glide goes. */
interface Destination {
  /** The artwork there, which the map's marker goes to. */
  position: number;
  /** Where the wall comes to stand, also when it hangs anew on the way. */
  restingX: (hang: Hang, screen: number) => number;
  /** The wall stays, so it is scrolled there. Otherwise an artwork opens at the end. */
  stays: boolean;
  /** The end of the zoom that the glide may start before. */
  zoomed?: Promise<unknown>;
}

interface Glide {
  hang: Hang;
  destination: Destination;
  cancel: () => void;
  stop: () => void;
  finish: () => void;
}

/** Where the wall rests with an artwork in the middle, or as near to it as it gets. */
function restingX(hang: Hang, position: number, screen: number): number {
  const { x, width } = hang.placeOf(position);
  const middle = x + width / 2 - screen / 2;
  return Math.min(Math.max(0, middle), hang.width - screen);
}

// What a glide moves: the wall as its plaster and all that hangs on it, but not the light
// between them, which stays where it is in the room.
const MOVES = ".wall-run-plaster, .wall-run-art";

/** What the wall shows because of its glides. */
export interface Glided {
  /** Null while there is no glide. */
  passing: Passing | null;
  /** How far the art hangs from where it did on the plaster. After a detour everything
   * hangs where it belongs again, and the plaster behind it goes along unseen. */
  plasterShift: number;
}

/** Let the page above glide the wall along to an artwork or its start, and tell what
 * passes. */
export function useWallGlide(scroll: WallScroll, ref: Ref<WallGlide>): Glided {
  const [passing, setPassing] = useState<Passing | null>(null);
  const [plasterShift, setPlasterShift] = useState(0);
  // Rendering the wall on the way gives it new handlers.
  const scrollRef = useRef(scroll);
  scrollRef.current = scroll;
  const glideRef = useRef<Glide | null>(null);

  const glideTo = async (position: number, zoomed?: Promise<unknown>) => {
    glideRef.current?.stop();
    const { hang, scroller, origin } = scrollRef.current;
    if (!hang || !scroller || position >= hang.count) {
      return;
    }
    const from = origin + scroller.scrollLeft;
    const { x: left, width } = hang.placeOf(position);
    if (left >= from && left + width <= from + scroller.clientWidth) {
      return;
    }
    await travel({
      position,
      restingX: (now, screen) => restingX(now, position, screen),
      stays: false,
      zoomed,
    });
  };

  const glideHome = async () => {
    glideRef.current?.stop();
    await travel({ position: 0, restingX: () => 0, stays: true });
  };

  const glideAlong = async (position: number) => {
    glideRef.current?.stop();
    const restingAt = (hang: Hang, screen: number) =>
      stopOf(hang, position, screen);
    await travel({ position, restingX: restingAt, stays: true });
    const { hang, scroller, origin, position: marker } = scrollRef.current;
    if (
      hang &&
      scroller &&
      Math.abs(
        origin + scroller.scrollLeft - restingAt(hang, scroller.clientWidth),
      ) < 1
    ) {
      // Several artworks share a stop, and the marker stays where it was asked to go.
      marker.set(position);
    }
  };

  const travel = async (destination: Destination) => {
    const { hang, scroller, origin, position: marker } = scrollRef.current;
    if (!hang || !scroller) {
      return;
    }
    const { position, zoomed } = destination;
    const screen = scroller.clientWidth;
    const from = origin + scroller.scrollLeft;
    const to = destination.restingX(hang, screen);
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
    // What hangs after the join is this far from where it belongs, until the end.
    const shift = detour ? detourShift(detour) : 0;
    const distance = to + shift - from;
    const firstMarked = marker.get();

    await new Promise<void>((resolve) => {
      let motions: Animation[] = [];
      let frame = 0;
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
        if (destination.stays) {
          rest(to, true);
          return;
        }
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
          arrive();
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
        destination,
        cancel,
        stop: () => rest(wallX(), isBeyond()),
        finish: () => rest(to, true),
      };
      glideRef.current = glide;
      // The browser moves the wall by itself, so that it goes on evenly while the page
      // decodes pictures. All that passes hangs there before it starts.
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
      frame = requestAnimationFrame(follow);
    });
  };

  // Another size of the window hangs everything elsewhere, so the wall goes straight to
  // where the artwork hangs now.
  useLayoutEffect(() => {
    const glide = glideRef.current;
    const { hang, scroller } = scroll;
    if (glide && glide.hang !== hang) {
      glide.cancel();
      setPassing(null);
      const { position, restingX: restingAt } = glide.destination;
      if (hang && scroller && position < hang.count) {
        scroll.moveTo(restingAt(hang, scroller.clientWidth));
      }
    }
  }, [scroll.hang]);

  useImperativeHandle(
    ref,
    () => ({
      glideTo,
      glideHome,
      glideAlong,
      stop: () => glideRef.current?.stop(),
      finish: () => glideRef.current?.finish(),
    }),
    [],
  );
  useEffect(() => () => glideRef.current?.cancel(), []);
  return { passing, plasterShift };
}
