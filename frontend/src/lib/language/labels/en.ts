import type { Period } from "@/lib/periods";

/** Join names as in "Boats, Harbors or 4 others". */
type Join = (names: string[]) => string;

const isDecadeOrCentury = (from: number, to: number) =>
  to - from === 9 || to - from === 99;

/** A period as it follows "from". */
function periodInSentence(period: Period | null): string {
  if (!period) {
    return "an unknown year";
  }
  if ("before" in period) {
    return `before ${period.before}`;
  }
  const { from } = period;
  if (!("to" in period)) {
    return `${from} or later`;
  }
  const { to } = period;
  return isDecadeOrCentury(from, to) ? `the ${from}s` : `${from} to ${to}`;
}

/** What filters and groups works, and is no name that a user gave. */
export const en = {
  favorites: "Favorites",
  /** In the name of a work for screen readers, after its title. */
  withoutArtist: "artist unknown",
  /** Works without one of these. */
  none: {
    artist: "Artist unknown",
    style: "No style yet",
    year: "Year unknown",
    tag: "No tags yet",
    collection: "In no collection",
  },
  period: (period: Period) => {
    if ("before" in period) {
      return `Before ${period.before}`;
    }
    const { from } = period;
    if (!("to" in period)) {
      return `${from} and later`;
    }
    const { to } = period;
    return isDecadeOrCentury(from, to) ? `${from}s` : `${from} to ${to}`;
  },
  /** Under a title of the wall. Null stands for works without one. */
  inSentence: {
    artists: (names: (string | null)[], join: Join) =>
      `by ${join(names.map((name) => name ?? "an unknown artist"))}`,
    styles: (names: (string | null)[], join: Join) =>
      join(names.map((name) => name ?? "no style yet")),
    periods: (periods: (Period | null)[], join: Join) =>
      `from ${join(periods.map(periodInSentence))}`,
  },
};
