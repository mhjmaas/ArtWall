/** How long the queue still takes, as people say it. */

export interface RoughTime {
  /** 1 only for a minute. */
  count: number;
  unit: "minute" | "hour" | "day";
}

/** Round a time to minutes, or else to hours or days. */
export function roughTime(seconds: number): RoughTime {
  const minutes = seconds / 60;
  const hours = minutes / 60;
  const days = hours / 24;
  if (days >= 1.5) {
    return { count: Math.round(days), unit: "day" };
  }
  if (hours >= 1.5) {
    return { count: Math.round(hours), unit: "hour" };
  }
  return { count: Math.max(1, Math.round(minutes)), unit: "minute" };
}
