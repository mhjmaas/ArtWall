import { dutch, type Forms } from "@/lib/language/writing";
import { roughTime, type RoughTime } from "@/lib/roughTime";

const UNITS: Record<RoughTime["unit"], Forms> = {
  minute: { one: "minuut", other: "minuten" },
  // Dutch has no plural for hours that pass.
  hour: { one: "uur", other: "uur" },
  day: { one: "dag", other: "dagen" },
};

export function about(seconds: number): string {
  if (seconds < 60) {
    return "minder dan een minuut";
  }
  const { count, unit } = roughTime(seconds);
  return count === 1
    ? "ongeveer een minuut"
    : `ongeveer ${dutch.counted(count, UNITS[unit])}`;
}
