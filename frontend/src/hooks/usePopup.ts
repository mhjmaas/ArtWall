import { useCallback, useEffect, useRef, useState, type FocusEvent } from "react";

/**
 * A panel that opens from a button and closes without a change: with Escape, with a
 * press beside it, or when the keyboard goes on to something else.
 */
export function usePopup<Panel extends HTMLElement>() {
  const [open, setOpen] = useState(false);
  /** Holds the button and the panel. */
  const areaRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<Panel>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  const close = useCallback(() => {
    const { activeElement } = document;
    setOpen(false);
    // Something else that was pressed keeps the focus.
    if (
      activeElement === document.body ||
      areaRef.current?.contains(activeElement)
    ) {
      buttonRef.current?.focus();
    }
  }, []);

  useEffect(() => {
    if (!open) {
      return;
    }
    panelRef.current?.focus();
    const closeOnEscape = (event: KeyboardEvent) => {
      const { target } = event;
      // A question that was asked from the panel closes first.
      const inQuestion = target instanceof Element && target.closest("dialog");
      if (event.key === "Escape" && !inQuestion) {
        // So that nothing else closes with it.
        event.preventDefault();
        event.stopPropagation();
        close();
      }
    };
    const closeOutside = (event: MouseEvent) => {
      if (areaRef.current && !event.composedPath().includes(areaRef.current)) {
        close();
      }
    };
    window.addEventListener("keydown", closeOnEscape, { capture: true });
    window.addEventListener("click", closeOutside);
    return () => {
      window.removeEventListener("keydown", closeOnEscape, { capture: true });
      window.removeEventListener("click", closeOutside);
    };
  }, [open, close]);

  const closeOnBlur = ({
    currentTarget,
    relatedTarget,
  }: FocusEvent<HTMLElement>) => {
    // The keyboard went on to something that the panel might cover.
    if (relatedTarget && !currentTarget.contains(relatedTarget)) {
      setOpen(false);
    }
  };

  return {
    open,
    toggle: () => (open ? close() : setOpen(true)),
    close,
    areaRef,
    panelRef,
    buttonRef,
    closeOnBlur,
  };
}
