import { flushSync } from "react-dom";

type Direction = "in" | "out";

// The frame that grows from the wall into the detail page, and back.
const ARTWORK_NAME = "zoom-artwork";
// Without its place on the screen, the wall zooms by this much around the middle.
const UNPLACED_SCALE = 2.5;
// A wall that was not open before has to load its sections, and the zoom waits
// for it this long, in steps.
const WALL_WAIT_MS = 320;
const WALL_STEP_MS = 16;

let zooming: ViewTransition | null = null;

/** A zoom is under way, so the detail page comes in without its own motion. */
export function isZooming(): boolean {
  return document.documentElement.dataset.zoom !== undefined;
}

/** Zoom in from an artwork on the wall to its detail page. */
export function zoomIn(
  artworkId: string,
  place: number | null,
  open: () => void,
): void {
  zoom("in", artworkId, place, open);
}

/** Zoom out from an artwork's detail page to its place on the wall. */
export function zoomOut(
  artworkId: string,
  place: number | null,
  close: () => void,
): void {
  zoom("out", artworkId, place, close);
}

/**
 * The browser pictures the page before and after the change. The artwork's frame
 * moves between its place on the wall and the detail page, and the picture of the
 * wall moves with it as if a camera came closer: the artworks around it go off
 * at the sides, and come back from there when the camera moves away.
 */
function zoom(
  direction: Direction,
  artworkId: string,
  place: number | null,
  change: () => void,
) {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (still || typeof document.startViewTransition !== "function") {
    change();
    return;
  }
  const root = document.documentElement;
  root.dataset.zoom = direction;
  // Each frame is measured while its page is there.
  let onWall: HTMLElement | null = null;
  let wallPlace: DOMRect | null = null;
  let detailPlace: DOMRect | null = null;
  let camera: Animation | null = null;
  const findWallFrame = (): boolean => {
    onWall = nameWallFrame(artworkId, place);
    wallPlace = onWall?.getBoundingClientRect() ?? null;
    return onWall !== null;
  };
  if (direction === "in") {
    findWallFrame();
  } else {
    detailPlace = detailFrame();
  }
  const transition = document.startViewTransition(async () => {
    flushSync(change);
    if (direction === "in") {
      detailPlace = detailFrame();
      return;
    }
    // The page holds still meanwhile, and timers go on where frames may not.
    for (let waited = 0; !findWallFrame() && waited < WALL_WAIT_MS; ) {
      await new Promise((resolve) => window.setTimeout(resolve, WALL_STEP_MS));
      waited += WALL_STEP_MS;
    }
  });
  zooming = transition;
  transition.ready.then(
    () => {
      if (detailPlace) {
        camera = moveCamera(direction, wallPlace, detailPlace);
      }
    },
    () => {
      // Rejects when there is no zoom, as in a hidden tab. The page changes anyway.
    },
  );
  const end = () => {
    // Kept on the page, it would hold the next zoom's pictures of the pages.
    camera?.cancel();
    onWall?.style.removeProperty("view-transition-name");
    if (zooming === transition) {
      zooming = null;
      delete root.dataset.zoom;
    }
  };
  transition.finished.then(end, end);
}

/**
 * Name the artwork's frame on the wall, while it is on the screen. Of several, it is
 * the one at the artwork's own place.
 */
function nameWallFrame(
  artworkId: string,
  place: number | null,
): HTMLElement | null {
  const links = document.querySelectorAll<HTMLElement>(
    `#wall [data-artwork-id="${CSS.escape(artworkId)}"]`,
  );
  const onScreen = [...links].flatMap((link) => {
    const frame = link.querySelector<HTMLElement>(".framed-picture");
    const box = frame?.getBoundingClientRect();
    return frame && box && box.right > 0 && box.left < window.innerWidth
      ? [{ frame, own: link.dataset.place === String(place) }]
      : [];
  });
  const frame = (onScreen.find(({ own }) => own) ?? onScreen.at(0))?.frame;
  if (!frame) {
    return null;
  }
  frame.style.viewTransitionName = ARTWORK_NAME;
  return frame;
}

function detailFrame(): DOMRect | null {
  return (
    document
      .querySelector(".detail-picture > .framed-picture")
      ?.getBoundingClientRect() ?? null
  );
}

/**
 * Move the picture of the wall as the frame on it moves: the frame's place on the
 * wall ends up where it hangs on the detail page.
 */
function moveCamera(
  direction: Direction,
  wall: DOMRect | null,
  detail: DOMRect,
): Animation {
  const scale = wall ? detail.width / wall.width : UNPLACED_SCALE;
  const from = wall
    ? { x: wall.left + wall.width / 2, y: wall.top + wall.height / 2 }
    : { x: window.innerWidth / 2, y: window.innerHeight / 2 };
  const to = wall
    ? { x: detail.left + detail.width / 2, y: detail.top + detail.height / 2 }
    : from;
  const closer: Keyframe = {
    transformOrigin: "0 0",
    transform:
      `translate(${to.x - scale * from.x}px, ${to.y - scale * from.y}px) ` +
      `scale(${scale})`,
    opacity: 0,
  };
  const away: Keyframe = { transformOrigin: "0 0", transform: "none", opacity: 1 };
  const style = getComputedStyle(document.documentElement);
  return document.documentElement.animate(
    direction === "in" ? [away, closer] : [closer, away],
    {
      // As the frame's own move, so that it stays in its place on the wall.
      duration: milliseconds(style.getPropertyValue("--duration-zoom")),
      delay: milliseconds(style.getPropertyValue("--zoom-wait")),
      easing: style.getPropertyValue("--ease-settle"),
      fill: "both",
      pseudoElement:
        direction === "in"
          ? "::view-transition-old(root)"
          : "::view-transition-new(root)",
    },
  );
}

/** A CSS time, which the build may write in seconds. None is no time. */
function milliseconds(time: string): number {
  const value = Number.parseFloat(time);
  if (Number.isNaN(value)) {
    return 0;
  }
  return time.trim().endsWith("ms") ? value : value * 1000;
}
