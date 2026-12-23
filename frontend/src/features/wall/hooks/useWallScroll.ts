import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type RefObject,
} from "react";
import { flushSync } from "react-dom";
import { createHang, wholeX, type Hang } from "@/features/wall/lib/hang";
import type { WallAnchor } from "@/lib/navigation/wallAnchor";
import { loweredRows, wallRows, type Rows, type WallSize } from "@/lib/hangGroups";
import { usePageKeys } from "@/lib/keyboard";
import { createWallPosition, type WallPosition } from "@/features/wall/lib/wallPosition";
import type { WallSection } from "@/lib/wallSections";
import { glideWithWheel } from "@/lib/wheelGlide";

// Browsers limit an element's size (about 17 million pixels in Firefox) and lose
// sub-pixel precision far from its start. The scrolled run stays shorter than
// this, and a longer wall slides along behind it.
const MAX_RUN_WIDTH = 4_000_000;
// Slide the wall when the screen comes this close to an end of the run.
const RUN_EDGE = 250_000;
// Space kept beside an artwork that the keyboard brings into view.
const REVEAL_MARGIN = 48;

/** The part of the wall being shown. */
interface View {
  /** Where the wall was when its visible groups last changed. */
  x: number;
  /** The wall position at the run's start. */
  origin: number;
}

export interface WallScroll {
  hang: Hang | null;
  /** Null when the wall has a single layout, or is not measured yet. */
  rows: Rows | null;
  origin: number;
  runWidth: number;
  /** The groups near the screen, from the first to the last. */
  firstGroup: number;
  lastGroup: number;
  scroller: HTMLElement | null;
  /** How high the wall is, without what goes on behind the filter drawer. */
  height: number;
  setWall: (wall: HTMLElement | null) => void;
  setScroller: (scroller: HTMLElement | null) => void;
  onScroll: () => void;
  moveTo: (x: number) => void;
  /** The screen shows x while something else than its scroll moves the wall. */
  passBy: (x: number) => void;
  position: WallPosition;
  /** Whether the logo that is painted on the wall is on the screen. */
  showsLogo: boolean;
  /** Go to an artwork, or to its section's heading when it is the first. */
  jumpTo: (position: number) => void;
  /** Bring all of an artwork onto the screen at once. */
  reveal: (position: number) => void;
  /** Keep the artwork in the middle of the screen in view on the next hang. */
  holdMiddle: () => void;
}

function runOrigin(x: number, wallWidth: number, current: number): number {
  const last = Math.max(0, wallWidth - MAX_RUN_WIDTH);
  const origin = Math.min(current, last);
  const inRun = x - origin;
  const nearStart = origin > 0 && inRun < RUN_EDGE;
  const nearEnd = origin < last && inRun > MAX_RUN_WIDTH - RUN_EDGE;
  return nearStart || nearEnd
    ? Math.round(Math.min(last, Math.max(0, x - MAX_RUN_WIDTH / 2)))
    : origin;
}

/**
 * Follow one sideways scroll along a wall of any length. A wall that is lowered for a
 * while, by the filter drawer, hangs no more rows than its height suits.
 */
export function useWallScroll(
  sections: readonly WallSection[],
  chosenRows: Rows | null,
  lowered: boolean,
  anchorMoves: number,
  anchorRef: RefObject<WallAnchor | null>,
  revealRef: RefObject<number | null>,
  onAnchor: () => void,
): WallScroll {
  const [wall, setWall] = useState<HTMLElement | null>(null);
  const [scroller, setScroller] = useState<HTMLElement | null>(null);
  const [size, setSize] = useState<WallSize | null>(null);
  const [view, setView] = useState<View>({ x: 0, origin: 0 });
  const [wallPosition] = useState(createWallPosition);
  const [atLogo, setAtLogo] = useState(true);
  const pendingXRef = useRef<number | null>(null);
  // Where this hook last put the scroll, to tell it from the user's scrolling.
  const placedRef = useRef<number | null>(null);

  const rows = size && lowered ? loweredRows(size, chosenRows) : chosenRows;
  const hang = useMemo(
    () =>
      size && sections.length > 0 ? createHang(sections, size, rows) : null,
    [sections, size, rows],
  );
  const screen = size?.width ?? 0;
  const groupsNear = (x: number): [number, number] =>
    hang ? [hang.groupAtX(x - screen), hang.groupAtX(x + 2 * screen)] : [0, -1];
  const [firstGroup, lastGroup] = groupsNear(view.x);

  useLayoutEffect(() => {
    if (!wall) {
      return;
    }
    const measure = () =>
      setSize((previous) =>
        previous?.width === wall.clientWidth &&
        previous.height === wall.clientHeight
          ? previous
          : { width: wall.clientWidth, height: wall.clientHeight },
      );
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(wall);
    return () => observer.disconnect();
    // Lowering the wall changes its height, which is measured before it shows.
  }, [wall, lowered]);

  const showPosition = (x: number) => {
    if (hang) {
      // The wall's last screen starts well before its last artwork.
      const atEnd = x > 0 && x > hang.width - screen - 1;
      wallPosition.set(atEnd ? hang.count - 1 : hang.anchorAt(x).position);
      setAtLogo(hang.logo !== null && x < hang.logo.x + hang.logo.width);
    }
  };

  const place = (x: number) => {
    if (hang) {
      pendingXRef.current = Math.min(Math.max(0, x), hang.width - screen);
      showPosition(pendingXRef.current);
      setView({
        x: pendingXRef.current,
        origin: runOrigin(pendingXRef.current, hang.width, view.origin),
      });
    }
  };
  const placeRef = useRef(place);
  placeRef.current = place;

  const anchorTo = (x: number | null) => {
    anchorRef.current = hang && x !== null && x > 0 ? hang.anchorAt(x) : null;
    onAnchor();
  };

  const moveTo = (x: number) => {
    place(x);
    anchorTo(pendingXRef.current);
  };

  const passBy = (x: number) => {
    showPosition(x);
    anchorTo(x);
  };

  const jumpTo = (target: number) => {
    if (hang) {
      moveTo(hang.stopX(target));
      // Not what is at the start of the screen now: several artworks share it, and
      // moving on from here should count from the one that was asked for.
      wallPosition.set(target);
    }
  };

  const reveal = (position: number) => {
    if (!hang || !scroller) {
      return;
    }
    const { x: left, width } = hang.placeOf(position);
    const x = view.origin + scroller.scrollLeft;
    const target = wholeX(x, left, width, screen, REVEAL_MARGIN);
    if (target !== x) {
      flushSync(() => moveTo(target));
    }
  };

  const holdMiddle = () => {
    // Until the wall is scrolled, every step keeps the same artwork.
    if (hang && scroller && anchorRef.current?.keptAt === null) {
      anchorRef.current = hang.middleAnchorAt(
        view.origin + scroller.scrollLeft,
      );
      onAnchor();
    }
  };

  // A new hang, or another position for the anchored artwork, keeps what was on
  // screen on screen. An artwork that has to be on it comes to the middle if not.
  useLayoutEffect(() => {
    if (hang && scroller) {
      const anchor = anchorRef.current;
      const x = anchor ? hang.anchorX(anchor) : 0;
      const reveal = revealRef.current;
      revealRef.current = null;
      const shown =
        reveal === null || reveal >= hang.count
          ? x
          : revealedX(x, hang.placeOf(reveal), screen);
      placeRef.current(shown);
      if (shown !== x) {
        anchorTo(pendingXRef.current);
      }
    }
  }, [anchorRef, revealRef, anchorMoves, hang, scroller]);

  useLayoutEffect(() => {
    if (scroller && pendingXRef.current !== null) {
      scroller.scrollLeft = pendingXRef.current - view.origin;
      placedRef.current = scroller.scrollLeft;
      pendingXRef.current = null;
    }
  }, [scroller, view]);

  const onScroll = () => {
    if (!hang || !scroller || pendingXRef.current !== null) {
      return;
    }
    const x = view.origin + scroller.scrollLeft;
    if (scroller.scrollLeft !== placedRef.current) {
      placedRef.current = null;
      anchorTo(x);
      showPosition(x);
    }
    if (runOrigin(x, hang.width, view.origin) !== view.origin) {
      flushSync(() => place(x));
      return;
    }
    const [first, last] = groupsNear(x);
    if (first !== firstGroup || last !== lastGroup) {
      setView({ x, origin: view.origin });
    }
  };

  useEffect(() => {
    return scroller ? glideWithWheel(scroller) : undefined;
  }, [scroller]);

  usePageKeys(
    scroller
      ? {
          ArrowLeft: () => stride(scroller, -0.5),
          ArrowRight: () => stride(scroller, 0.5),
          PageUp: () => stride(scroller, -0.9),
          PageDown: () => stride(scroller, 0.9),
          Home: () => moveTo(0),
          End: () => moveTo(Infinity),
        }
      : {},
  );

  return {
    hang,
    rows: size && wallRows(size, rows),
    origin: view.origin,
    runWidth: Math.min(hang?.width ?? 0, MAX_RUN_WIDTH),
    firstGroup,
    lastGroup,
    scroller,
    height: size?.height ?? 0,
    setWall,
    setScroller,
    onScroll,
    moveTo,
    passBy,
    position: wallPosition,
    showsLogo: atLogo && hang?.logo !== null,
    jumpTo,
    reveal,
    holdMiddle,
  };
}

/** Stay at x with half of a place on the screen, or bring it to the middle. */
function revealedX(
  x: number,
  { x: left, width }: { x: number; width: number },
  screen: number,
): number {
  const shown = Math.min(left + width, x + screen) - Math.max(left, x);
  return shown >= width / 2 ? x : left + width / 2 - screen / 2;
}

/** Move by a share of the screen's width. */
function stride(scroller: HTMLElement, share: number): void {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  scroller.scrollBy({
    left: share * scroller.clientWidth,
    behavior: still ? "auto" : "smooth",
  });
}
