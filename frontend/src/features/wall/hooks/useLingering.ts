import { useEffect, useState, type RefObject } from "react";

/**
 * Tell whether something that closed is still to be drawn, because the transitions
 * that take it away are not over. Without any, as with reduced motion, it goes at
 * once.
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
    const transitions = ref.current?.getAnimations() ?? [];
    // A transition that is cut short rejects, and is over as well.
    void Promise.allSettled(transitions.map(({ finished }) => finished)).then(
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
