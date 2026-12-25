import {
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
  type Ref,
} from "react";
import type { Hang } from "@/features/wall/lib/hang";
import { useGlideAlong, type Glide, type Passing } from "./useGlideAlong";
import type { WallScroll } from "./useWallScroll";

export interface WallGlide {
  /** Glide along until an artwork is in the middle, unless all of it shows already.
   * Resolves once the wall stands still. It may start before a zoom has ended, which
   * then resolves the second one. */
  glideTo: (position: number, zoomed?: Promise<unknown>) => Promise<void>;
  /** Glide along until x is at the left of the screen, and rest there. The user's
   * scrolling or a press stands it still on the way, where it stays. */
  glideToX: (x: number) => Promise<void>;
  /** Stand still where the wall is now, or at the end when it has glided there. */
  stop: () => void;
  /** Go to the end of the glide at once. */
  finish: () => void;
}

/** Where the wall rests with an artwork in the middle, or as near to it as it gets. */
function restingX(hang: Hang, position: number, screen: number): number {
  const { x, width } = hang.placeOf(position);
  const middle = x + width / 2 - screen / 2;
  return Math.min(Math.max(0, middle), hang.width - screen);
}

/** What the wall shows because of its glides. */
export interface Glided {
  /** Null while there is no glide. */
  passing: Passing | null;
  /** How far the art hangs from where it did on the plaster. After a detour everything
   * hangs where it belongs again, and the plaster behind it goes along unseen. */
  plasterShift: number;
}

/** Let the page above glide the wall along to an artwork, and tell what passes. */
export function useWallGlide(scroll: WallScroll, ref: Ref<WallGlide>): Glided {
  const [passing, setPassing] = useState<Passing | null>(null);
  const [plasterShift, setPlasterShift] = useState(0);
  // Rendering the wall on the way gives it new handlers.
  const scrollRef = useRef(scroll);
  scrollRef.current = scroll;
  const glideRef = useRef<Glide | null>(null);
  const glideAlong = useGlideAlong({
    scrollRef,
    glideRef,
    setPassing,
    setPlasterShift,
  });

  const glideTo = async (position: number, zoomed?: Promise<unknown>) => {
    glideRef.current?.stop();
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
    const to = restingX(hang, position, screen);
    if (to === from) {
      return;
    }
    await glideAlong({ hang, scroller, from, to, position, screen, zoomed });
  };

  /** Glide along to a place on the wall, and rest there at the end. */
  const glideToX = async (x: number) => {
    glideRef.current?.stop();
    const { hang, scroller, origin } = scrollRef.current;
    if (!hang || !scroller) {
      return;
    }
    const screen = scroller.clientWidth;
    const from = origin + scroller.scrollLeft;
    const to = Math.min(Math.max(0, x), hang.width - screen);
    if (to === from) {
      return;
    }
    await glideAlong({
      hang,
      scroller,
      from,
      to,
      position: hang.anchorAt(to).position,
      screen,
      settle: true,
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
      if (hang && scroller && glide.position < hang.count) {
        const screen = scroller.clientWidth;
        scroll.moveTo(
          glide.x === undefined
            ? restingX(hang, glide.position, screen)
            : Math.min(Math.max(0, glide.x), hang.width - screen),
        );
      }
    }
  }, [scroll.hang]);

  useImperativeHandle(
    ref,
    () => ({
      glideTo,
      glideToX,
      stop: () => glideRef.current?.stop(),
      finish: () => glideRef.current?.finish(),
    }),
    [],
  );
  useEffect(() => () => glideRef.current?.cancel(), []);
  return { passing, plasterShift };
}
