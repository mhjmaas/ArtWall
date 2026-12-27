/** What is gone from the page, and leaves in its old place. */

/** Where an element is in its positioned ancestor, whatever moves it meanwhile. */
export interface Place {
  left: number;
  top: number;
  width: number;
  height: number;
}

export function placeOf(element: HTMLElement): Place {
  return {
    left: element.offsetLeft,
    top: element.offsetTop,
    width: element.offsetWidth,
    height: element.offsetHeight,
  };
}

/** How far a motion is, from 0 to 1 with its easing, also of an element that is gone
 * from the page. One that has yet to start is at 0 when it fills backwards, and one that
 * is over has no progress. */
export function progressOf(motion: Animation | null): number {
  return motion?.effect?.getComputedTiming().progress ?? 1;
}

/** Put an element that is gone back in its parent, out of reach, at its old place, or
 * without one where the styles of the parent put it. It goes with its motion. React is
 * done with it. One that is only hidden stays where it is, and a copy leaves. */
export function leave(
  gone: HTMLElement,
  parent: Element,
  place: Place | null,
  keyframes: PropertyIndexedKeyframes,
  timing: KeyframeAnimationOptions,
): Animation {
  // Not always a copy, as a picture in one can be loaded anew, and is empty meanwhile.
  const leaving = gone.isConnected
    ? (gone.cloneNode(true) as HTMLElement)
    : gone;
  leaving.getAnimations().forEach((motion) => motion.cancel());
  leaving.dataset.leaving = "";
  leaving.inert = true;
  leaving.ariaHidden = "true";
  if (place) {
    Object.assign(leaving.style, {
      position: "absolute",
      gridArea: "auto",
      margin: "0",
      left: `${place.left}px`,
      top: `${place.top}px`,
      width: `${place.width}px`,
      height: `${place.height}px`,
    });
  }
  parent.append(leaving);
  const motion = leaving.animate(keyframes, { ...timing, fill: "both" });
  motion.onfinish = () => leaving.remove();
  return motion;
}
