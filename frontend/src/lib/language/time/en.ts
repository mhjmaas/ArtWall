import { english } from "@/lib/language/writing";
import { roughTime } from "@/lib/roughTime";

/** As in "about 4 days", "about a minute", and "less than a minute", for how long
 * something still takes. */
export function about(seconds: number): string {
  if (seconds < 60) {
    return "less than a minute";
  }
  const { count, unit } = roughTime(seconds);
  return count === 1
    ? "about a minute"
    : `about ${english.counted(count, { one: unit, other: `${unit}s` })}`;
}
