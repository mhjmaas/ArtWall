/** What the server tells the user: words, or words with a time for {time}, which
 * only the browser knows how to write. */

export type Told = string | { text: string; time: number };

export function isTold(value: unknown): value is Told {
  return (
    typeof value === "string" ||
    (typeof value === "object" &&
      value !== null &&
      "text" in value &&
      typeof value.text === "string" &&
      "time" in value &&
      typeof value.time === "number")
  );
}

/** A time of the day, such as 15:40, from seconds since 1970. Rounded up, so that
 * it is not too early. */
export function clockTime(seconds: number): string {
  return new Date(Math.ceil(seconds / 60) * 60_000).toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function inPlainWords(told: Told): string {
  return typeof told === "string"
    ? told
    : told.text.replace("{time}", clockTime(told.time));
}
