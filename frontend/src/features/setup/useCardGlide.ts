import { useLayoutEffect, useRef, type RefObject } from "react";
import { settling } from "@/lib/motion";

/** What a part shows may still be loading for this long after it opened. */
const LOADING_MS = 2_000;
/** Further beside the words than anything of theirs is drawn, such as an outline. */
const BESIDE = "-60px";

const pixels = (length: string | undefined) =>
  Number.parseFloat(length ?? "") || 0;

/**
 * Have the foot of the card glide to where it belongs once the card shows something
 * else. The card itself keeps its place. What it shows may come a moment later, and
 * the foot glides on to the height of that.
 *
 * The card has its new height at once, and only what is drawn of it glides there: its
 * surface, and the foot with buttons if it has one. While the height itself changes,
 * Safari draws the words that move in it a few pixels off, and puts them right with a
 * jerk at the end.
 */
export function useCardGlide(
  cardRef: RefObject<HTMLElement | null>,
  wordsRef: RefObject<HTMLElement | null>,
  /** What the card shows. */
  shown: string,
  moving: boolean,
): void {
  /** The height that the card had when this last looked. */
  const heightRef = useRef<number | null>(null);
  const glidesRef = useRef<Animation[]>([]);
  const loadingUntilRef = useRef(0);

  const follow = () => {
    const card = cardRef.current;
    const words = wordsRef.current;
    if (!card || !words) {
      return;
    }
    const box = card.getBoundingClientRect();
    const before = heightRef.current;
    heightRef.current = box.height;
    if (before === null || before === box.height) {
      return;
    }
    const drawn = before - pixels(getComputedStyle(card, "::before").bottom);
    /** How far the surface still has to go, down or up. */
    const way = box.height - drawn;
    glidesRef.current.forEach((glide) => glide.cancel());
    glidesRef.current = [];
    const timing = settling("--duration-part");
    if (!timing || performance.now() > loadingUntilRef.current) {
      return;
    }
    const glides = [
      card.animate(
        { bottom: [`${way}px`, "0px"] },
        { ...timing, pseudoElement: "::before" },
      ),
    ];
    const foot = card.querySelector(":scope > .card-foot");
    /** Where the words end: at the foot, or else at the end of the surface. */
    const end = foot ? foot.getBoundingClientRect().top : box.bottom;
    if (foot) {
      glides.push(foot.animate({ translate: [`0 ${-way}px`, "0 0"] }, timing));
    }
    if (way > 0) {
      // No words where the surface has yet to come. They may be on their way up or
      // down too, in the same time.
      const { bottom } = words.getBoundingClientRect();
      const [, down] = getComputedStyle(words).translate.split(" ");
      const below = bottom - end;
      const clip = (hidden: number) =>
        `inset(${BESIDE} ${BESIDE} ${hidden}px ${BESIDE})`;
      glides.push(
        words.animate(
          { clipPath: [clip(below + way), clip(below - pixels(down))] },
          timing,
        ),
      );
    }
    glidesRef.current = glides;
  };

  useLayoutEffect(() => {
    if (moving && heightRef.current !== null) {
      loadingUntilRef.current = performance.now() + LOADING_MS;
      follow();
    }
  }, [shown]);

  useLayoutEffect(() => {
    const card = cardRef.current;
    if (!card) {
      return;
    }
    const observer = new ResizeObserver(follow);
    observer.observe(card);
    return () => observer.disconnect();
  }, []);
}
