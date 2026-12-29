import { folderName } from "@/lib/folderPaths";
import { english } from "@/lib/language/writing";
import type { Period } from "@/lib/periods";

/** A folder inside a sentence, by the last name of its path. The art folder has an empty
 * one. */
export const called = (folder: string) =>
  folder ? `“${folderName(folder)}”` : "your art folder";

export const isDecadeOrCentury = (from: number, to: number) =>
  to - from === 9 || to - from === 99;

const { languageName } = english;

/** What filters and groups works, and is no name that a user gave. */
export const en = {
  favorites: "Favorites",
  savedSearch: (name: string) => `${name}, saved search`,
  /** The folder with all art. */
  artRoot: "Art root",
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
  /** Works that could not be translated into a language, and the same where there is
   * little room, such as on a filter that is on. */
  untranslated: (language: string) =>
    `Not translated to ${languageName(language)}`,
  notTranslated: "Not translated",
  statuses: {
    curated: "Curated",
    "match-not-confirmed": "Match not confirmed",
    "unable-to-match": "Unable to match",
    "checked-by-you": "Checked by you",
    waiting: "Waiting",
    "not-curated": "Not curated",
  },
};
