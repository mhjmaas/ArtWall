import { useLayoutEffect, useRef } from "react";

/**
 * Keep the keyboard and the screen with a panel that takes the label's place: the
 * panel while it is open, and then the button that opened it.
 */
export function usePanelFocus(
  open: boolean,
  {
    subject = "",
    startAtTop = false,
  }: {
    /** The panel starts over for another subject. */
    subject?: string;
    /** Show the page from its top, even when the panel does not fit then. */
    startAtTop?: boolean;
  },
) {
  const panelRef = useRef<HTMLElement>(null);
  // The layout may show one of two, and only that one can take the focus.
  const ledgeButtonRef = useRef<HTMLButtonElement>(null);
  const sideButtonRef = useRef<HTMLButtonElement>(null);
  const openedForRef = useRef<string | null>(null);

  useLayoutEffect(() => {
    const openedFor = openedForRef.current;
    openedForRef.current = open ? subject : null;
    if (open && openedFor !== subject) {
      // The panel is about the artwork, so as much of it as fits stays in view.
      window.scrollTo(0, 0);
      if (!startAtTop) {
        panelRef.current?.scrollIntoView({ block: "nearest" });
      }
      panelRef.current?.focus({ preventScroll: true });
    } else if (
      !open &&
      openedFor === subject &&
      document.activeElement === document.body
    ) {
      ledgeButtonRef.current?.focus({ preventScroll: true });
      sideButtonRef.current?.focus({ preventScroll: true });
    }
  }, [subject, open]);

  return { panelRef, ledgeButtonRef, sideButtonRef };
}
