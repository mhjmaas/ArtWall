import { useEffect, useRef } from "react";

/**
 * Whether a key is for the page, and not for a field, a browser shortcut, or a part
 * of the page that has keys of its own.
 */
function isPlainKey(event: KeyboardEvent): boolean {
  const { target } = event;
  const inField =
    target instanceof HTMLInputElement ||
    target instanceof HTMLTextAreaElement ||
    target instanceof HTMLSelectElement ||
    (target instanceof HTMLElement && target.isContentEditable) ||
    (target instanceof Element && target.closest("[data-own-keys]") !== null);
  const modified =
    event.altKey || event.ctrlKey || event.metaKey || event.shiftKey;
  return !inField && !modified && !event.defaultPrevented;
}

/** Give keys a meaning anywhere on the page, instead of what the browser does. */
export function usePageKeys(
  actions: Record<string, (event: KeyboardEvent) => void>,
): void {
  const actionsRef = useRef(actions);
  actionsRef.current = actions;
  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      const action = actionsRef.current[event.key];
      if (action && isPlainKey(event)) {
        event.preventDefault();
        action(event);
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, []);
}
