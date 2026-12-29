/** What the user presses while the wall glides along by itself. */

// These press a button, or leave something.
const SKIP_KEYS = new Set(["Enter", " ", "Escape"]);

/**
 * Take what the user presses while the wall glides, and keep it from being scrolled
 * meanwhile. A press skips the rest as soon as it is down, or only once it is a click,
 * where what comes to be under it would take the click. Returns a way to let go again.
 */
export function holdInput(
  pressed: "pointerdown" | "click",
  skip: () => void,
  /** What started the glide may still be let go, which is no press on the way. */
  startedBy?: string,
): () => void {
  const press = (event: MouseEvent) => {
    const isStart =
      startedBy !== undefined &&
      event.target instanceof Element &&
      event.target.closest(startedBy) !== null;
    if (event.button === 0 && !isStart) {
      skip();
    }
  };
  const pressKey = (event: KeyboardEvent) => {
    const { key, repeat, altKey, ctrlKey, metaKey } = event;
    if (altKey || ctrlKey || metaKey || key === "Tab") {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    // The key that started the glide may still be down.
    if (SKIP_KEYS.has(key) && !repeat) {
      skip();
    }
  };
  const holdWheel = (event: WheelEvent) => {
    // With Control it zooms the page.
    if (!event.ctrlKey) {
      event.preventDefault();
      event.stopPropagation();
    }
  };
  window.addEventListener(pressed, press, { capture: true });
  window.addEventListener("keydown", pressKey, { capture: true });
  window.addEventListener("wheel", holdWheel, { capture: true, passive: false });
  return () => {
    window.removeEventListener(pressed, press, { capture: true });
    window.removeEventListener("keydown", pressKey, { capture: true });
    window.removeEventListener("wheel", holdWheel, { capture: true });
  };
}
