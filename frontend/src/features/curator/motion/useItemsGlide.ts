import { useLayoutEffect, useRef, type RefObject } from "react";
import { settling, type MotionTiming } from "@/lib/motion";
import { leave, placeOf, progressOf, type Place } from "./leaving";

/** Room beside the items for what is drawn around them. */
const BESIDE = "-8px";

/** How an item differs from how it is at rest. */
interface Offset {
  x: number;
  y: number;
  width: number;
  height: number;
  opacity: number;
}

const AT_REST: Offset = { x: 0, y: 0, width: 0, height: 0, opacity: 1 };

interface Item {
  element: HTMLElement;
  place: Place;
  /** Where its last motion came from. */
  from: Offset;
  motions: Animation[];
}

interface Laid {
  windowWidth: number;
  height: number;
  items: Map<string, Item>;
}

interface Options {
  duration: `--duration-${string}`;
  /** Draw nothing above and below the items, so that they come and go at the ends. */
  clipped?: boolean;
  /** Where items go when all of them make room for others at once. */
  way?: "up" | "down";
}

/** How an item is drawn now, which may be on its way. */
function drawnOf({ from, motions }: Item): Offset {
  const left = 1 - progressOf(motions[0] ?? null);
  return {
    x: from.x * left,
    y: from.y * left,
    width: from.width * left,
    height: from.height * left,
    opacity: 1 - (1 - from.opacity) * left,
  };
}

function move(item: Item, from: Offset, timing: MotionTiming): void {
  const { element, place } = item;
  item.motions.forEach((motion) => motion.cancel());
  const scale =
    element.dataset.scales !== undefined ? 1 + from.width / place.width : 1;
  item.from = from;
  item.motions = [
    element.animate(
      {
        transformOrigin: ["0 0", "0 0"],
        translate: [`${from.x}px ${from.y}px`, "0px 0px"],
        scale: [scale, 1],
        opacity: [from.opacity, 1],
      },
      timing,
    ),
  ];
  // Only the surface of a card (card-motion.css) glides to another height.
  if (from.height !== 0 && element.classList.contains("gliding-card")) {
    item.motions.push(
      element.animate(
        { bottom: [`${-from.height}px`, "0px"] },
        { ...timing, pseudoElement: "::before" },
      ),
    );
  }
}

/** How far the items beside one that comes or goes move on the page, when it is at an
 * end of them. In the middle, and beside one that goes to another column, it stays. */
function besideMoved(
  keys: string[],
  key: string,
  moved: Map<string, { x: number; y: number }>,
): number {
  const at = keys.indexOf(key);
  const before = keys.slice(0, at).filter((other) => moved.has(other));
  const after = keys.slice(at + 1).filter((other) => moved.has(other));
  if (before.length > 0 && after.length > 0) {
    return 0;
  }
  const beside = moved.get(before.at(-1) ?? after[0] ?? "");
  return beside && beside.x === 0 ? beside.y : 0;
}

/**
 * Have the children with a `data-item` glide to their new places after a render, as in
 * a queue: new ones fade in, and those that are gone fade out, and at the ends they go
 * along with the ones beside them. A child with `data-scales` glides to its new size
 * too, and one that is a `gliding-card` to its new height.
 *
 * The children have their places at once, and only what is drawn moves. Another change
 * goes on from where everything is.
 */
export function useItemsGlide(
  containerRef: RefObject<HTMLElement | null>,
  { duration, clipped = false, way }: Options,
): void {
  const laidRef = useRef<Laid | null>(null);

  // After every render, as anything can move the items.
  useLayoutEffect(() => {
    const container = containerRef.current;
    const last = laidRef.current;
    if (!container) {
      laidRef.current = null;
      return;
    }
    const items = new Map<string, Item>();
    for (const element of container.children) {
      if (!(element instanceof HTMLElement) || element.offsetHeight === 0) {
        continue;
      }
      const { item: key, leaving } = element.dataset;
      if (key !== undefined && leaving === undefined) {
        const known = last?.items.get(key);
        const same = known?.element === element ? known : undefined;
        items.set(key, {
          element,
          place: placeOf(element),
          from: same?.from ?? AT_REST,
          motions: same?.motions ?? [],
        });
      }
    }
    const { innerWidth: windowWidth } = window;
    const height = container.offsetHeight;
    laidRef.current = { windowWidth, height, items };
    const timing = settling(duration);
    // Another size of the window lays everything out anew.
    if (!last || !timing || last.windowWidth !== windowWidth) {
      return;
    }

    /** How far each item that stays moved on the page. */
    const moved = new Map<string, { x: number; y: number }>();
    for (const [key, { place }] of items) {
      const before = last.items.get(key)?.place;
      if (before) {
        moved.set(key, {
          x: place.left - before.left,
          y: place.top - before.top,
        });
      }
    }
    const gone = [...last.items].filter(([key]) => !items.has(key));
    const isNew = [...items.keys()].some((key) => !moved.has(key));
    const replaced = moved.size === 0 && gone.length > 0 && isNew && way;
    const step = (place: Place) =>
      replaced ? (way === "up" ? -place.height : place.height) : 0;
    let moves = gone.length > 0;

    for (const [key, item] of items) {
      const before = last.items.get(key);
      const { place } = item;
      if (!before) {
        const y = step(place) || besideMoved([...items.keys()], key, moved);
        move(item, { ...AT_REST, y: -y, opacity: 0 }, timing);
        moves = true;
        continue;
      }
      const by = {
        x: before.place.left - place.left,
        y: before.place.top - place.top,
        width: before.place.width - place.width,
        height: before.place.height - place.height,
      };
      if (by.x || by.y || by.width || by.height) {
        const drawn = drawnOf(before);
        const from = {
          x: drawn.x + by.x,
          y: drawn.y + by.y,
          width: drawn.width + by.width,
          height: drawn.height + by.height,
          opacity: drawn.opacity,
        };
        move(item, from, timing);
        moves = true;
      }
    }
    for (const [key, item] of gone) {
      const { y, opacity } = drawnOf(item);
      const to =
        step(item.place) || besideMoved([...last.items.keys()], key, moved);
      leave(
        item.element,
        container,
        item.place,
        { translate: [`0px ${y}px`, `0px ${to}px`], opacity: [opacity, 0] },
        timing,
      );
    }
    if (clipped && moves) {
      const below = Math.min(0, height - last.height);
      const clip = `inset(0 ${BESIDE} ${below}px)`;
      container.animate({ clipPath: [clip, clip] }, timing);
    }
  });
}
