const MINUTE_MS = 60_000;
const DAY_MS = 24 * 60 * MINUTE_MS;

const ago = (count: number, unit: string) =>
  `${count} ${unit}${count === 1 ? "" : "s"} ago`;

function startOfDay(time: number): number {
  return new Date(time).setHours(0, 0, 0, 0);
}

/** Tell when something was, as in "10 minutes ago" or "yesterday". */
export function timeAgo(then: number, now: number): string {
  const minutes = Math.floor((now - then) / MINUTE_MS);
  if (minutes < 1) {
    return "just now";
  }
  if (minutes < 60) {
    return ago(minutes, "minute");
  }
  // Rounded, because a day can have 23 or 25 hours.
  const days = Math.round((startOfDay(now) - startOfDay(then)) / DAY_MS);
  if (days === 0) {
    return ago(Math.floor(minutes / 60), "hour");
  }
  return days === 1 ? "yesterday" : ago(days, "day");
}
