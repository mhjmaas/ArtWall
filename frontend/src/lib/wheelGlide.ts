const LINE_HEIGHT = 40;
// A wheel notch arrives as one big jump and a trackpad as many small ones.
const NOTCH = 50;
const GLIDE_SHARE = 0.22;

/** Let a vertical wheel move an element sideways. Returns a clean-up function. */
export function glideWithWheel(scroller: HTMLElement): () => void {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  let remaining = 0;
  let frame = 0;
  let lastLeft = 0;
  // Where the glide is, because the browser may round what it scrolls to.
  let exact = 0;

  const glide = () => {
    // A key, a touch, or a jump that moves the wall ends the glide.
    if (Math.abs(scroller.scrollLeft - lastLeft) > 1) {
      remaining = 0;
      frame = 0;
      return;
    }
    const distance = Math.abs(remaining);
    const step =
      Math.sign(remaining) *
      Math.min(distance, Math.max(1, distance * GLIDE_SHARE));
    remaining -= step;
    exact += step;
    scroller.scrollLeft = exact;
    lastLeft = scroller.scrollLeft;
    if (Math.abs(lastLeft - exact) > 1) {
      // At an end of the wall, it goes no further.
      exact = lastLeft;
    }
    frame = remaining === 0 ? 0 : requestAnimationFrame(glide);
  };

  const handleWheel = (event: WheelEvent) => {
    const sideways = Math.abs(event.deltaX) >= Math.abs(event.deltaY);
    // Control zooms, also as a trackpad pinch, and shift already goes sideways.
    if (sideways || event.ctrlKey || event.shiftKey) {
      return;
    }
    event.preventDefault();
    const unit =
      event.deltaMode === WheelEvent.DOM_DELTA_LINE
        ? LINE_HEIGHT
        : event.deltaMode === WheelEvent.DOM_DELTA_PAGE
          ? scroller.clientWidth
          : 1;
    const delta = event.deltaY * unit;
    const smallStep = Math.abs(delta) < NOTCH && remaining === 0;
    if (smallStep || still.matches) {
      scroller.scrollLeft += delta;
      return;
    }
    // Turning the wheel back stops the glide at once.
    remaining = remaining * delta < 0 ? delta : remaining + delta;
    if (!frame) {
      lastLeft = scroller.scrollLeft;
      exact = lastLeft;
      frame = requestAnimationFrame(glide);
    }
  };

  scroller.addEventListener("wheel", handleWheel, { passive: false });
  return () => {
    scroller.removeEventListener("wheel", handleWheel);
    cancelAnimationFrame(frame);
  };
}
