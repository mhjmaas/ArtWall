import { useLayoutEffect, useRef, type RefObject } from "react";
import { settling } from "@/lib/motion";

/**
 * Have the words of a step fade out where they were, once those of another step take
 * their place. A copy of them does that, over the page and out of reach.
 */
export function useWordsLeaving(
  /** What the words and the card are in. */
  mainRef: RefObject<HTMLElement | null>,
  wordsRef: RefObject<HTMLElement | null>,
  /** What the page shows. The words are another element for each. */
  shown: string,
  moving: boolean,
): void {
  const lastRef = useRef<{
    words: HTMLElement;
    left: number;
    top: number;
    width: number;
  } | null>(null);
  const cameAtRef = useRef(Number.NEGATIVE_INFINITY);

  const note = () => {
    const words = wordsRef.current;
    if (words) {
      const { offsetLeft: left, offsetTop: top, offsetWidth: width } = words;
      lastRef.current = { words, left, top, width };
    }
  };

  useLayoutEffect(() => {
    const last = lastRef.current;
    note();
    const timing = settling("--duration-quick");
    if (!moving || !last || !timing || last.words === wordsRef.current) {
      return;
    }
    const cameAt = cameAtRef.current;
    cameAtRef.current = performance.now();
    if (cameAtRef.current - cameAt < timing.duration) {
      // They had yet to fade in.
      return;
    }
    const copy = last.words.cloneNode(true) as HTMLElement;
    copy.removeAttribute("data-arrives");
    copy.classList.add("first-setup-leaving");
    copy.inert = true;
    copy.ariaHidden = "true";
    Object.assign(copy.style, {
      left: `${last.left}px`,
      top: `${last.top}px`,
      width: `${last.width}px`,
    });
    mainRef.current?.append(copy);
    const fade = copy.animate(
      { opacity: [1, 0] },
      { duration: timing.duration, easing: "ease-out", fill: "forwards" },
    );
    fade.onfinish = () => copy.remove();
  }, [shown]);

  useLayoutEffect(() => {
    const main = mainRef.current;
    if (!main) {
      return;
    }
    // Whatever moves the words changes the size of one of these.
    const observer = new ResizeObserver(note);
    [main, ...main.children].forEach((one) => observer.observe(one));
    return () => observer.disconnect();
  }, []);
}
