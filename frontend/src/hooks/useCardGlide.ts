import { useLayoutEffect, useRef, type RefObject } from "react";
import { settling } from "@/lib/motion";

/** What a card shows may still be loading for this long after it opened. */
const LOADING_MS = 2_000;
/** Further beside the words than anything of theirs is drawn, such as an outline. */
const BESIDE = "-60px";

const pixels = (length: string | undefined) =>
  Number.parseFloat(length ?? "") || 0;

const footOf = (card: HTMLElement) =>
  card.querySelector<HTMLElement>(":scope > .card-foot");

/** Where a card is on the page once nothing moves. */
interface Place {
  top: number;
  bottom: number;
  /** Where the card ends for the user: at the end of its foot, which can stay in view
   * while the card goes on behind the ledge. */
  end: number;
  hasFoot: boolean;
  /** How far the page was scrolled. */
  scrolled: number;
}

function placeOf(card: HTMLElement): Place {
  const { scrollY } = window;
  const box = card.getBoundingClientRect();
  const foot = footOf(card);
  const bottom = box.bottom + scrollY;
  let end = bottom;
  if (foot) {
    const [, down] = getComputedStyle(foot).translate.split(" ");
    end = foot.getBoundingClientRect().bottom - pixels(down) + scrollY;
  }
  return {
    top: box.top + scrollY,
    bottom,
    end,
    hasFoot: foot !== null,
    scrolled: scrollY,
  };
}

/**
 * Have the ends of a card glide to where they belong once the card shows something
 * else: its foot, and also its top where the card hangs in the middle of the page. What
 * it shows may come a moment later, and the ends glide on to the height of that.
 *
 * The card has its new height at once, and only what is drawn of it glides there: its
 * surface (card-motion.css), the words along with its top, and the foot with buttons if
 * it has one. While the height itself changes, Safari draws the words that move in it a
 * few pixels off, and puts them right with a jerk at the end.
 */
export function useCardGlide(
  cardRef: RefObject<HTMLElement | null>,
  wordsRef: RefObject<HTMLElement | null>,
  /** What the card shows. */
  shown: string,
  moving: boolean,
): void {
  /** The place that the card had when this last looked. */
  const placeRef = useRef<Place | null>(null);
  const glidesRef = useRef<Animation[]>([]);
  const loadingUntilRef = useRef(0);

  const follow = () => {
    const card = cardRef.current;
    const words = wordsRef.current;
    if (!card || !words) {
      return;
    }
    const before = placeRef.current;
    const now = placeOf(card);
    placeRef.current = now;
    if (
      before === null ||
      (before.top === now.top &&
        before.bottom === now.bottom &&
        before.hasFoot === now.hasFoot)
    ) {
      return;
    }
    // Both ends may still be on their way from the last time.
    const surface = getComputedStyle(card, "::before");
    const isGliding = glidesRef.current.some(
      ({ playState }) => playState !== "finished",
    );
    const drawnTop = before.top + pixels(surface.top);
    const drawnEnd =
      (isGliding ? before.bottom - pixels(surface.bottom) : before.end) +
      // A foot kept its place in the window, and not on the page.
      (before.hasFoot ? now.scrolled - before.scrolled : 0);
    glidesRef.current.forEach((glide) => glide.cancel());
    glidesRef.current = [];
    const timing = settling("--duration-part");
    if (!timing || performance.now() > loadingUntilRef.current) {
      return;
    }

    /** How far the top still has to go up, and the end down. */
    const up = drawnTop - now.top;
    const down = now.end - drawnEnd;
    const glides = [
      card.animate(
        {
          top: [`${up}px`, "0px"],
          bottom: [
            `${now.bottom - drawnEnd}px`,
            // What is left of the card is behind the ledge.
            `${now.bottom - now.end}px`,
          ],
        },
        { ...timing, pseudoElement: "::before" },
      ),
    ];
    const foot = footOf(card);
    if (foot) {
      glides.push(foot.animate({ translate: [`0 ${-down}px`, "0 0"] }, timing));
    }
    // The words may be on their way to their place too, in the same time, by their
    // translate. So they go along with the top by their transform.
    const frames: PropertyIndexedKeyframes = {};
    if (up !== 0) {
      frames.transform = [`translateY(${up}px)`, "translateY(0)"];
    }
    if (up + down > 0) {
      // No words where the surface has yet to come.
      const { bottom } = words.getBoundingClientRect();
      const [, drift] = getComputedStyle(words).translate.split(" ");
      /** Where the words end: at the foot, or else at the end of the surface. */
      const end = now.end - now.scrolled - (foot?.offsetHeight ?? 0);
      const below = bottom - end;
      const clip = (hidden: number) =>
        `inset(${BESIDE} ${BESIDE} ${hidden}px ${BESIDE})`;
      frames.clipPath = [clip(below + up + down), clip(below - pixels(drift))];
    }
    if (frames.transform || frames.clipPath) {
      glides.push(words.animate(frames, timing));
    }
    glidesRef.current = glides;
  };

  useLayoutEffect(() => {
    if (moving && placeRef.current !== null) {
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
    // What the card hangs in moves it too, such as when the window changes.
    if (card.parentElement) {
      observer.observe(card.parentElement);
    }
    const notePlace = () => {
      placeRef.current &&= placeOf(card);
    };
    window.addEventListener("scroll", notePlace, { passive: true });
    // The page around it can rise as it comes in (turn.css), which is no glide.
    const noteArrival = ({ target }: AnimationEvent) => {
      if (target instanceof Node && target !== card && target.contains(card)) {
        notePlace();
      }
    };
    window.addEventListener("animationend", noteArrival);
    return () => {
      observer.disconnect();
      window.removeEventListener("scroll", notePlace);
      window.removeEventListener("animationend", noteArrival);
    };
  }, []);
}
