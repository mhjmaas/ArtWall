/** Reading the motion tokens of styles/tokens.css, for what only a script can move. */

/** A CSS time, which the build may write in seconds. None is no time. */
export function milliseconds(time: string): number {
  const value = Number.parseFloat(time);
  if (Number.isNaN(value)) {
    return 0;
  }
  return time.trim().endsWith("ms") ? value : value * 1000;
}

/** How long something moves and how, or null when nothing is to move. */
export function settling(
  duration: `--duration-${string}`,
): { duration: number; easing: string } | null {
  const style = getComputedStyle(document.documentElement);
  const time = milliseconds(style.getPropertyValue(duration));
  return time > 0
    ? { duration: time, easing: style.getPropertyValue("--ease-settle") }
    : null;
}
