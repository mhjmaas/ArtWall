import { folderName } from "@/lib/folderPaths";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

/** A folder inside a sentence, by the last name of its path. The art folder has an empty
 * one. */
export const called = (folder: string) =>
  folder ? `“${folderName(folder)}”` : "je kunstmap";

export const isDecade = (from: number, to: number) => to - from === 9;

export const nl: typeof en = {
  favorites: "Favorieten",
  savedSearch: (name) => `${name}, opgeslagen zoekopdracht`,
  artRoot: "Kunstmap",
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
  kinds: { art: "Kunst", "ai-image": "AI-afbeeldingen", other: "Overig" },
  untranslated: (language) =>
    `Niet vertaald naar het ${dutch.languageName(language)}`,
  notTranslated: "Niet vertaald",
  statuses: {
    curated: "Gecureerd",
    "match-not-confirmed": "Match niet bevestigd",
    "unable-to-match": "Geen match gevonden",
    "checked-by-you": "Door jou nagekeken",
    waiting: "Wachten",
    "not-curated": "Niet gecureerd",
  },
};
