import type { HeadingFilter } from "@/lib/headingFilters";
import { folderName, pathLabel } from "@/lib/folderPaths";
import type { Period } from "@/lib/periods";
import { isDecade, nl as labels } from "@/lib/language/labels/nl";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

/** Name a few things, as in "Boten, Havens of 4 andere". */
const few = (names: string[]) =>
  dutch.eitherOf(names, (others) => `${others} andere`);

/** People are "anderen", with an n. */
const fewArtists = (names: string[], most?: number) =>
  dutch.eitherOf(names, (others) => `${others} anderen`, most);

/** Words of Artwall start with a capital only at the start: "Vóór 1600 of jaren 1880".
 * "AI" keeps its own. */
const inTitle = (words: string, index: number) =>
  index === 0 || /^\p{Lu}{2}/u.test(words)
    ? words
    : words.charAt(0).toLowerCase() + words.slice(1);

/** Each period with its own preposition, because they differ. */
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

const STATUS_IN_SENTENCE = {
  curated: "gecureerd",
  "match-not-confirmed": "met een match die niet bevestigd is",
  "unable-to-match": "zonder match",
  "checked-by-you": "door jou nagekeken",
  waiting: "in de wachtrij",
  "not-curated": "niet gecureerd",
};

const KIND_IN_SENTENCE = {
  art: "kunst",
  "ai-image": "AI-afbeeldingen",
  other: "overige afbeeldingen",
};

function title(filter: HeadingFilter): string {
  switch (filter.by) {
    case "status":
      return few(
        filter.chosen.map((status) => labels.statuses[status]).map(inTitle),
      );
    case "kind":
      return few(filter.chosen.map((kind) => labels.kinds[kind]).map(inTitle));
    case "folder":
      return few(filter.chosen.map(folderName));
    case "style":
      return few(
        filter.chosen.map(
          (name, index) => name ?? inTitle(labels.none.style, index),
        ),
      );
    case "artist":
      return fewArtists(
        filter.chosen.map(
          (name, index) => name ?? inTitle(labels.none.artist, index),
        ),
      );
    case "year":
      return few(
        filter.chosen
          .map((period) => (period ? labels.period(period) : labels.none.year))
          .map(inTitle),
      );
    case "collection":
    case "tag":
      return few(filter.chosen);
    case "favorites":
      return labels.favorites;
    case "untranslated":
      return labels.untranslated(filter.language);
    case "search":
      return `“${filter.words}”`;
  }
}

function phrase(filter: HeadingFilter): string {
  switch (filter.by) {
    case "status":
      return dutch.eitherOf(
        filter.chosen.map((status) => STATUS_IN_SENTENCE[status]),
        (others) => `met ${others} andere statussen`,
      );
    case "kind":
      return `alleen ${few(filter.chosen.map((kind) => KIND_IN_SENTENCE[kind]))}`;
    case "folder":
      return `in ${few(filter.chosen.map(pathLabel))}`;
    case "style":
      return few(filter.chosen.map((name) => name ?? "nog zonder stijl"));
    case "artist":
      return `van ${fewArtists(
        filter.chosen.map((name) => name ?? "een onbekende kunstenaar"),
        4,
      )}`;
    case "year":
      return dutch.eitherOf(
        filter.chosen.map(periodInSentence),
        (others) => `uit ${others} andere periodes`,
      );
    case "collection":
      return `in ${few(filter.chosen)}`;
    case "tag":
      return `met tag ${few(filter.chosen)}`;
    case "favorites":
      return "alleen favorieten";
    case "untranslated":
      return `niet vertaald naar het ${dutch.languageName(filter.language)}`;
    case "search":
      return `met “${filter.words}”`;
  }
}

export const nl: typeof en = {
  title,
  under: (around, filters) =>
    [around, ...filters.map(phrase)].filter(Boolean).join(", "),
  folders: (paths) => few(paths.map(pathLabel)),
};
