/**
 * Copies of what hangs on the screen. They stand in for the wall while another one
 * loads, in a layer over it, and go on with the motion that the wall was in.
 */

import { endMotions, isOnScreen, motionsOf } from "./hangMotion";

export const HEADING = "hung-heading";
// Set on a copy that is on its way out, and removes itself.
const LEAVING = "leaving";

interface Motion {
  keyframes: Keyframe[];
  timing: KeyframeAnimationOptions;
  time: CSSNumberish | null;
}

export interface StandIns {
  artworks: HTMLElement[];
  headings: HTMLElement[];
}

function readMotions(element: HTMLElement): Motion[] {
  return motionsOf(element).flatMap(({ id, effect, currentTime }) =>
    effect instanceof KeyframeEffect
      ? [
          {
            keyframes: effect.getKeyframes(),
            timing: { ...effect.getTiming(), id },
            time: currentTime,
          },
        ]
      : [],
  );
}

/** Copy how a hung element looks, without what makes it a link or an artwork. */
function copyLook(hung: HTMLElement): HTMLElement {
  const copy = document.createElement("div");
  copy.className = hung.classList.contains(HEADING) ? HEADING : "absolute";
  copy.append(...[...hung.childNodes].map((node) => node.cloneNode(true)));
  drawAtOnce(copy);
  if (hung.dataset.artworkId) {
    copy.dataset.standsFor = hung.dataset.artworkId;
  }
  return copy;
}

/** Leave no empty frame for a moment, where the picture is in memory already. */
export function drawAtOnce(hung: HTMLElement): void {
  for (const image of hung.querySelectorAll("img")) {
    image.decoding = "sync";
  }
}

/** Let copies take the place of a wall that is about to be cleared. */
export function standIn(wall: HTMLElement, layer: HTMLElement): void {
  const hung = [...wall.querySelectorAll<HTMLElement>(`a, .${HEADING}`)]
    .map((source) => ({ source, motions: readMotions(source) }))
    .filter(
      ({ source, motions }) =>
        motions.length > 0 || isOnScreen(source.getBoundingClientRect()),
    );
  const run = wall.firstElementChild;
  if (run) {
    layer.style.setProperty(
      "--wall-frame-width",
      getComputedStyle(run).getPropertyValue("--wall-frame-width"),
    );
  }
  // A copy hangs where its source rests, and moves as that did.
  hung.forEach(({ source }) => endMotions(source));
  const origin = layer.getBoundingClientRect();
  const copies = hung.map(({ source, motions }) => {
    const { left, top, width, height } = source.getBoundingClientRect();
    const copy = copyLook(source);
    Object.assign(copy.style, {
      left: `${left - origin.left}px`,
      top: `${top - origin.top}px`,
      width: `${width}px`,
      height: `${height}px`,
    });
    return { copy, motions };
  });
  layer.append(...copies.map(({ copy }) => copy));
  for (const { copy, motions } of copies) {
    for (const { keyframes, timing, time } of motions) {
      copy.animate(keyframes, timing).currentTime = time;
    }
  }
}

/** What is in the layer, except headings that fade out already. */
export function readStandIns(layer: HTMLElement): StandIns {
  const copies = [...layer.children].filter(
    (copy): copy is HTMLElement => copy instanceof HTMLElement,
  );
  return {
    artworks: copies.filter((copy) => !copy.classList.contains(HEADING)),
    headings: copies.filter(
      (copy) => copy.classList.contains(HEADING) && !isLeaving(copy),
    ),
  };
}

export function isLeaving(copy: HTMLElement): boolean {
  return LEAVING in copy.dataset;
}

/** Remove a copy once its last motion is over. */
export function removeAfter(copy: HTMLElement, motion: Animation): void {
  copy.dataset[LEAVING] = "";
  motion.onfinish = () => copy.remove();
}
