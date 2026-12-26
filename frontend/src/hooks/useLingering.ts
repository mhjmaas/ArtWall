import { useEffect, useState, type RefObject } from "react";

/**
 * Tell whether something that closed is still to be drawn, because the motion of the
 * element that takes it away is not over. Without any, as with reduced motion, it goes
 * at once. An event would not do: a browser may leave out the end of an animation that
 * takes no time.
 */
export function useLingering(
  open: boolean,
  ref: RefObject<HTMLElement | null>,
): boolean {
  const [shown, setShown] = useState(open);
  if (open && !shown) {
    setShown(true);
  }

  useEffect(() => {
    if (open || !shown) {
      return;
    }
    let current = true;
    const motions = ref.current?.getAnimations() ?? [];
    // What is cut short rejects, and is over as well.
    void Promise.allSettled(motions.map(({ finished }) => finished)).then(
      () => {
        if (current) {
          setShown(false);
        }
      },
    );
    // It may open again meanwhile.
    return () => {
      current = false;
    };
  }, [open, shown, ref]);

  return shown && !open;
}
