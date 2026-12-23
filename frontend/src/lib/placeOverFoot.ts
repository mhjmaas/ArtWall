/**
 * Keep a question over the foot of the card that it is in, so that the answers are
 * where the question came from. It is in front of the whole page, and would stand in
 * the middle otherwise. Return how to stop following the foot.
 */
export function placeOverFoot(dialog: HTMLDialogElement): (() => void) | undefined {
  const foot = dialog.closest<HTMLElement>(".card-foot");
  if (!foot) {
    return undefined;
  }
  dialog.dataset.overFoot = "";
  // The window, the page, and an on-screen keyboard can all move the foot, and the
  // page answers some of that later. So this looks again with every frame, for the
  // short time that a question is open.
  let frame = 0;
  const follow = () => {
    const { left, bottom, width } = foot.getBoundingClientRect();
    dialog.style.setProperty("--foot-left", `${left}px`);
    dialog.style.setProperty("--foot-below", `${window.innerHeight - bottom}px`);
    dialog.style.setProperty("--foot-width", `${width}px`);
    frame = window.requestAnimationFrame(follow);
  };
  follow();
  return () => window.cancelAnimationFrame(frame);
}
