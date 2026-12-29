import type { Writing } from "@/lib/language/writing";

const MINUTE_MS = 60_000;
const DAY_MS = 24 * 60 * MINUTE_MS;

function startOfDay(time: number): number {
  return new Date(time).setHours(0, 0, 0, 0);
}

/** How long ago something was, for the words of it. Null for less than a minute. */
export function timePassed(
  then: number,
  now: number,
): Parameters<Writing["ago"]> | null {
  const minutes = Math.floor((now - then) / MINUTE_MS);
  if (minutes < 1) {
    return null;
  }
  if (minutes < 60) {
    return [minutes, "minute"];
  }
  // Rounded, because a day can have 23 or 25 hours.
  const days = Math.round((startOfDay(now) - startOfDay(then)) / DAY_MS);
  return days === 0 ? [Math.floor(minutes / 60), "hour"] : [days, "day"];
}
