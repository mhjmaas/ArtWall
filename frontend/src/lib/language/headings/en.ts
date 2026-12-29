import type { HeadingFilter } from "@/lib/headingFilters";
import { folderName, pathLabel } from "@/lib/folderPaths";
import type { Period } from "@/lib/periods";
import { en as labels, isDecadeOrCentury } from "@/lib/language/labels/en";
import { english } from "@/lib/language/writing";

/** Name a few, as in "Boats, Harbors or 4 others". */
const few = (names: string[], most?: number) =>
  english.eitherOf(names, (others) => `${others} others`, most);

/** A period as it follows "from". */
function periodAfterFrom(period: Period | null): string {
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

const KIND_AFTER_ONLY = {
  art: "art",
  "ai-image": "AI images",
  other: "other pictures",
};

function title(filter: HeadingFilter): string {
  switch (filter.by) {
    case "status":
      return few(filter.chosen.map((status) => labels.statuses[status]));
    case "kind":
      return few(filter.chosen.map((kind) => labels.kinds[kind]));
    case "folder":
      return few(filter.chosen.map(folderName));
    case "style":
      return few(filter.chosen.map((name) => name ?? labels.none.style));
    case "artist":
      return few(filter.chosen.map((name) => name ?? labels.none.artist));
    case "year":
      return few(
        filter.chosen.map((period) =>
          period ? labels.period(period) : labels.none.year,
        ),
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

/** A filter in the line under a title. */
function phrase(filter: HeadingFilter): string {
  switch (filter.by) {
    case "status":
      return title(filter).toLowerCase();
    case "kind":
      return `only ${few(filter.chosen.map((kind) => KIND_AFTER_ONLY[kind]))}`;
    case "folder":
      return `in ${few(filter.chosen.map(pathLabel))}`;
    case "style":
      return few(filter.chosen.map((name) => name ?? "no style yet"));
    case "artist":
      // Four names still fit in the lines under a title.
      return `by ${few(
        filter.chosen.map((name) => name ?? "an unknown artist"),
        4,
      )}`;
    case "year":
      return `from ${few(filter.chosen.map(periodAfterFrom))}`;
    case "collection":
      return `in ${few(filter.chosen)}`;
    case "tag":
      return `tagged ${few(filter.chosen)}`;
    case "favorites":
      return "favorites only";
    case "untranslated":
      return `not translated to ${english.languageName(filter.language)}`;
    case "search":
      return `matching “${filter.words}”`;
  }
}

/** The words painted on the wall, from the filters. */
export const en = {
  title,
  /** Under a title: the folders around it, if there are any, and the filters. */
  under: (around: string, filters: HeadingFilter[]) =>
    [around, ...filters.map(phrase)].filter(Boolean).join(", "),
  /** Folders from different places, under a title with only their names. */
  folders: (paths: string[]) => few(paths.map(pathLabel)),
};
