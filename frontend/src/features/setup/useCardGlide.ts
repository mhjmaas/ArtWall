import { useLayoutEffect, useRef, type RefObject } from "react";
import { settling } from "@/lib/motion";

/** What a part shows may still be loading for this long after it opened. */
const LOADING_MS = 2_000;

/**
 * Have the foot of the card glide to where it belongs once the card shows something
 * else. The card itself keeps its place. What it shows may come a moment later, and
 * the foot glides on to the height of that.
 */
export function useCardGlide(
  cardRef: RefObject<HTMLElement | null>,
  wordsRef: RefObject<HTMLElement | null>,
  /** What the card shows. */
  shown: string,
  moving: boolean,
): void {
  // As it was last seen, because by the time that this hears of a change, the card
  // has its new height already.
  const heightRef = useRef<number | null>(null);
  const glideRef = useRef<Animation | null>(null);
  const loadingUntilRef = useRef(0);

  const glideFrom = (card: HTMLElement, height: number) => {
    glideRef.current?.cancel();
    const timing = settling("--duration-part");
    const target = card.offsetHeight;
    if (!timing || target === height) {
      return;
    }
    const glide = card.animate(
      [{ height: `${height}px` }, { height: `${target}px` }],
      timing,
    );
    glideRef.current = glide;
    card.dataset.gliding = "";
    const end = () => {
      if (glideRef.current === glide) {
        glideRef.current = null;
        delete card.dataset.gliding;
      }
    };
    // One that is cut short rejects, and is over as well.
    glide.finished.then(end, end);
  };

  useLayoutEffect(() => {
    const card = cardRef.current;
    if (!card) {
      return;
    }
    const observer = new ResizeObserver(() => {
      const before = heightRef.current;
      heightRef.current = card.offsetHeight;
      const loading = performance.now() < loadingUntilRef.current;
      if (loading && !glideRef.current && before !== null) {
        glideFrom(card, before);
      }
    });
    observer.observe(card);
    return () => observer.disconnect();
  }, []);

  useLayoutEffect(() => {
    const card = cardRef.current;
    const words = wordsRef.current;
    if (!card || !words || !moving || heightRef.current === null) {
      return;
    }
    loadingUntilRef.current = performance.now() + LOADING_MS;
    glideFrom(card, heightRef.current);
    const observer = new ResizeObserver(() => {
      // While the card glides, only its words tell that it has somewhere else to go.
      if (glideRef.current) {
        glideFrom(card, card.offsetHeight);
      }
    });
    observer.observe(words);
    return () => observer.disconnect();
  }, [shown]);
}
