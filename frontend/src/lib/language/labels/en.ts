import type { Period } from "@/lib/periods";

export const isDecadeOrCentury = (from: number, to: number) =>
  to - from === 9 || to - from === 99;

/** What filters and groups works, and is no name that a user gave. */
export const en = {
  favorites: "Favorites",
  savedSearch: (name: string) => `${name}, saved search`,
  /** The folder with all art. */
  artRoot: "Art root",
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
  /** What pictures are, as in "3 AI images". */
  kinds: { art: "Art", "ai-image": "AI images", other: "Other" },
  statuses: {
    curated: "Curated",
    "match-not-confirmed": "Match not confirmed",
    "unable-to-match": "Unable to match",
    "checked-by-you": "Checked by you",
    waiting: "Waiting",
    "not-curated": "Not curated",
  },
};
