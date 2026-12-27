import { useLayoutEffect, useRef, type RefObject } from "react";
import { settling } from "@/lib/motion";
import { leave, placeOf, progressOf, type Place } from "./leaving";

interface Shown {
  element: HTMLElement;
  place: Place;
  /** How it came, if it did not stand there from the start. */
  coming: Animation | null;
}

interface Fades {
  out: KeyframeAnimationOptions;
  into: KeyframeAnimationOptions;
}

const AT_ONCE: Fades = { out: { duration: 1 }, into: { duration: 1 } };

/** The last words are gone before the next ones come. */
function wordsTiming(): Fades | null {
  const out = settling("--duration-quick")?.duration;
  const into = settling("--duration-ink")?.duration;
  return out && into
    ? {
        out: { duration: out, easing: "ease-out" },
        into: { duration: into, delay: out, easing: "ease-out" },
      }
    : null;
}

/** The next picture comes over the last one, which goes once it is mostly covered, so
 * that the wall does not shine through both. */
function pictureTiming(): Fades | null {
  const whole = settling("--duration-mat")?.duration;
  return whole
    ? {
        out: { duration: whole * 0.6, delay: whole * 0.4, easing: "ease-in-out" },
        into: { duration: whole * 0.6, easing: "ease-in-out" },
      }
    : null;
}

/** Cut the words that leave off along with the end of their card, where it glides up to
 * a lower height (useItemsGlide.ts). */
function cutToHeight(leaving: Animation, lower: number): void {
  const timing = settling("--duration-part");
  const { effect } = leaving;
  if (lower > 0 && timing && effect instanceof KeyframeEffect) {
    effect.target?.animate(
      { clipPath: ["inset(0)", `inset(0 0 ${lower}px)`] },
      { ...timing, fill: "forwards" },
    );
  }
}

/** Play motions once a picture is there, or cannot be. */
function playOnceLoaded(image: HTMLImageElement, motions: Animation[]): void {
  if (image.complete) {
    return;
  }
  motions.forEach((motion) => motion.pause());
  const play = () => motions.forEach((motion) => motion.play());
  image.addEventListener("load", play, { once: true });
  image.addEventListener("error", play, { once: true });
}

/**
 * Fade from an element to the one that takes its place, which has another key. Words
 * fade out before the next ones fade in, as both would be hard to read. Pictures fade
 * into each other, once the next one has loaded.
 */
export function useCrossfade(
  ref: RefObject<HTMLElement | null>,
  what: "words" | "picture",
): void {
  const lastRef = useRef<Shown | null>(null);

  // After every render, as anything can move the element.
  useLayoutEffect(() => {
    const element = ref.current;
    const last = lastRef.current;
    if (!element) {
      lastRef.current = null;
      return;
    }
    const stays = last?.element === element;
    const shown: Shown = {
      element,
      place: placeOf(element),
      coming: stays ? last.coming : null,
    };
    lastRef.current = shown;
    const parent = element.parentElement;
    if (!last || stays || !parent) {
      return;
    }
    const image = what === "picture" ? element.querySelector("img") : null;
    const timing = what === "picture" ? pictureTiming() : wordsTiming();
    if (!timing && (!image || image.complete)) {
      return;
    }
    // Without motion, the last picture still stays until the next one is there.
    const { out, into } = timing ?? AT_ONCE;
    const leaving = leave(
      last.element,
      parent,
      what === "picture" ? null : last.place,
      // It may have been on its way in.
      { opacity: [progressOf(last.coming), 0] },
      out,
    );
    shown.coming = element.animate(
      { opacity: [0, 1] },
      { ...into, fill: "backwards" },
    );
    if (what === "words") {
      cutToHeight(leaving, last.place.height - shown.place.height);
    }
    if (image) {
      playOnceLoaded(image, [leaving, shown.coming]);
    }
  });
}
