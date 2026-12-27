import type { Period } from "@/lib/periods";
import type { en } from "./en";

const isDecade = (from: number, to: number) => to - from === 9;

/** Each with its own preposition, because they differ. */
function periodInSentence(period: Period | null): string {
  if (!period) {
    return "zonder jaar";
  }
  if ("before" in period) {
    return `van vóór ${period.before}`;
  }
  const { from } = period;
  if (!("to" in period)) {
    return `uit ${from} of later`;
  }
  const { to } = period;
  return isDecade(from, to) ? `uit de jaren ${from}` : `uit ${from}–${to}`;
}

export const nl: typeof en = {
  favorites: "Favorieten",
  withoutArtist: "kunstenaar onbekend",
  none: {
    artist: "Kunstenaar onbekend",
    style: "Nog geen stijl",
    year: "Jaar onbekend",
    tag: "Nog geen tags",
    collection: "In geen collectie",
  },
  period: (period) => {
    if ("before" in period) {
      return `Vóór ${period.before}`;
    }
    const { from } = period;
    if (!("to" in period)) {
      return `${from} en later`;
    }
    const { to } = period;
    return isDecade(from, to) ? `Jaren ${from}` : `${from}–${to}`;
  },
  inSentence: {
    artists: (names, join) =>
      `van ${join(names.map((name) => name ?? "een onbekende kunstenaar"))}`,
    styles: (names, join) =>
      join(names.map((name) => name ?? "nog zonder stijl")),
    periods: (periods, join) => join(periods.map(periodInSentence)),
  },
};
