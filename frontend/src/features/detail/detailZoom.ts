import { flushSync } from "react-dom";
import { milliseconds } from "@/lib/motion";
import { canMove } from "./pageMove";

type Direction = "in" | "out";

// The frame that grows from the wall into the detail page, and back.
const ARTWORK_NAME = "zoom-artwork";
// The dot beside it, while a Frame shows the artwork.
const DOT_NAME = "zoom-dot";
// The middle of the frame on the detail page, seen from its dot.
const DOT_ORIGIN = "--zoom-dot-origin";
// Moves the light of the detail page to the frame on the wall, for detail-zoom.css.
const LIGHT_ON_WALL = "--zoom-light-on-wall";
// Without its place on the screen, the wall zooms by this much around the middle.
const UNPLACED_SCALE = 2.5;
// A wall that was not open before has to load its sections, and the zoom waits
// for it this long, in steps.
const WALL_WAIT_MS = 320;
const WALL_STEP_MS = 16;

// The frame settles so gently that it is nearly there at this share of the zoom, and
// what follows can start as gently.
const LANDED_SHARE = 0.55;

let zooming: ViewTransition | null = null;

/** What a zoom comes to. Both resolve as well when it does not move or is skipped. */
export interface Zoom {
  /** The page has changed, and the frames are nearly in their places. */
  landed: Promise<unknown>;
  /** Nothing moves any more. */
  finished: Promise<unknown>;
}

const NO_ZOOM: Zoom = {
  landed: Promise.resolve(),
  finished: Promise.resolve(),
};

/** A zoom is under way, so the detail page comes in without its own motion. */
export function isZooming(): boolean {
  return document.documentElement.dataset.zoom !== undefined;
}

/** End a zoom that is under way where it was going. */
export function skipZoom(): void {
  zooming?.skipTransition();
}

/** Zoom in from an artwork on the wall to its detail page. */
export function zoomIn(
  artworkId: string,
  place: number | null,
  open: () => void,
): Zoom {
  return zoom("in", artworkId, place, open);
}

/** Zoom out from an artwork's detail page to its place on the wall. */
export function zoomOut(
  artworkId: string,
  place: number | null,
  close: () => void,
): Zoom {
  return zoom("out", artworkId, place, close);
}

/** Zoom out from an artwork that does not hang on the wall, or from a picture that was not
 * added. */
export function zoomOutUnplaced(close: () => void): Zoom {
  return zoom("out", null, null, close);
}

/**
 * The browser pictures the page before and after the change. The artwork's frame
 * moves between its place on the wall and the detail page, and the picture of the
 * wall moves with it as if a camera came closer: the artworks around it go off
 * at the sides, and come back from there when the camera moves away.
 */
function zoom(
  direction: Direction,
  /** Null for one that the wall does not have. */
  artworkId: string | null,
  place: number | null,
  change: () => void,
): Zoom {
  if (!canMove()) {
    change();
    return NO_ZOOM;
  }
  const root = document.documentElement;
  root.dataset.zoom = direction;
  // Each frame is measured while its page is there.
  let onWall: HTMLElement | null = null;
  let wallPlace: DOMRect | null = null;
  let detailPlace: DOMRect | null = null;
  let camera: Animation | null = null;
  /** False while the wall may still have to load. */
  const findWallFrame = (): boolean => {
    if (artworkId === null) {
      return document.querySelector("#wall [data-artwork-id]") !== null;
    }
    onWall = nameWallFrame(artworkId, place);
    wallPlace = onWall?.getBoundingClientRect() ?? null;
    return onWall !== null;
  };
  if (direction === "in") {
    findWallFrame();
  } else {
    detailPlace = detailFrame();
    placeDot(detailPlace);
  }
  const transition = document.startViewTransition(async () => {
    flushSync(change);
    if (direction === "in") {
      detailPlace = detailFrame();
      placeLight(wallPlace, detailPlace);
      placeDot(detailPlace);
      return;
    }
    // The page holds still meanwhile, and timers go on where frames may not.
    for (let waited = 0; !findWallFrame() && waited < WALL_WAIT_MS; ) {
      await new Promise((resolve) => window.setTimeout(resolve, WALL_STEP_MS));
      waited += WALL_STEP_MS;
    }
    placeLight(wallPlace, detailPlace);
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
    if (onWall) {
      nameFrame(onWall, "", "");
    }
    if (zooming === transition) {
      zooming = null;
      delete root.dataset.zoom;
      root.style.removeProperty(LIGHT_ON_WALL);
      root.style.removeProperty(DOT_ORIGIN);
    }
  };
  const finished = transition.finished.then(end, end);
  const landing = transition.ready.then(landed, () => finished);
  return {
    // Skipped before it started, it still has to change the page.
    landed: transition.updateCallbackDone.then(() =>
      Promise.race([landing, finished]),
    ),
    finished,
  };
}

/** Wait until the frames are nearly in their places. */
function landed(): Promise<void> {
  const { delay, duration } = zoomTiming();
  return new Promise((resolve) =>
    window.setTimeout(resolve, delay + duration * LANDED_SHARE),
  );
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
  nameFrame(frame, ARTWORK_NAME, DOT_NAME);
  return frame;
}

/** Name a frame on the wall and the dot beside it, or take their names away. */
function nameFrame(frame: HTMLElement, name: string, dotName: string): void {
  frame.style.viewTransitionName = name;
  const dot = frame.parentElement?.querySelector<HTMLElement>(
    ":scope > .frame-dot",
  );
  if (dot) {
    dot.style.viewTransitionName = dotName;
  }
}

function detailFrame(): DOMRect | null {
  return (
    document
      .querySelector(":is(.detail-picture, .adding-picture) > .framed-picture")
      ?.getBoundingClientRect() ?? null
  );
}

function middleOf(box: DOMRect): { x: number; y: number } {
  return { x: box.left + box.width / 2, y: box.top + box.height / 2 };
}

/** Set how the light of the detail page gets behind the frame on the wall. */
function placeLight(wall: DOMRect | null, detail: DOMRect | null): void {
  const { style } = document.documentElement;
  if (!wall || !detail) {
    // A zoom that this one ended may have left its own.
    style.removeProperty(LIGHT_ON_WALL);
    return;
  }
  const from = middleOf(detail);
  const to = middleOf(wall);
  style.setProperty(
    LIGHT_ON_WALL,
    `translate(${to.x - from.x}px, ${to.y - from.y}px) ` +
      `scale(${wall.width / detail.width})`,
  );
}

/** Set where the frame of the detail page is from its dot, to grow around it. */
function placeDot(detail: DOMRect | null): void {
  const { style } = document.documentElement;
  const dot = document
    .querySelector(".detail-picture > .frame-dot")
    ?.getBoundingClientRect();
  if (!dot || !detail) {
    style.removeProperty(DOT_ORIGIN);
    return;
  }
  const { x, y } = middleOf(detail);
  style.setProperty(DOT_ORIGIN, `${x - dot.left}px ${y - dot.top}px`);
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
    ? middleOf(wall)
    : { x: window.innerWidth / 2, y: window.innerHeight / 2 };
  const to = wall ? middleOf(detail) : from;
  const closer: Keyframe = {
    transformOrigin: "0 0",
    transform:
      `translate(${to.x - scale * from.x}px, ${to.y - scale * from.y}px) ` +
      `scale(${scale})`,
    opacity: 0,
  };
  const away: Keyframe = { transformOrigin: "0 0", transform: "none", opacity: 1 };
  return document.documentElement.animate(
    direction === "in" ? [away, closer] : [closer, away],
    {
      // As the frame's own move, so that it stays in its place on the wall.
      ...zoomTiming(),
      fill: "both",
      pseudoElement:
        direction === "in"
          ? "::view-transition-old(root)"
          : "::view-transition-new(root)",
    },
  );
}

/** How the stylesheet times this zoom. */
function zoomTiming() {
  const style = getComputedStyle(document.documentElement);
  return {
    duration: milliseconds(style.getPropertyValue("--duration-zoom")),
    delay: milliseconds(style.getPropertyValue("--zoom-wait")),
    easing: style.getPropertyValue("--ease-zoom"),
  };
}
