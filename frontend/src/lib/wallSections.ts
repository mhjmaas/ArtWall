/** The stretches of wall, and the words painted at the start of each. */

import type { CollectionOption, FolderSection } from "./api";
import type { Kind } from "./completeArtwork";
import {
  kindName,
  kindPhrase,
  NO_STYLE,
  statusName,
  type CurationStatus,
} from "./curation";
import {
  UNKNOWN_ARTIST,
  UNKNOWN_YEAR,
  worksLabel,
  type FilterState,
} from "./wallState";

export interface WallHeading {
  title: string;
  /** What else there is to say under the title, or nothing. */
  detail: string;
  /** The number of works. */
  note: string;
}

export interface WallSection {
  count: number;
  /** The section's name on the wall map. */
  name: string;
  /** Artwork outside of any folder hangs without one. */
  heading: WallHeading | null;
}

/** One kind of filter, as a heading by itself or in the line under another. */
interface FilterWords {
  title: string;
  /** What goes under the title when this is the title. */
  detail?: string;
  phrase: string;
}

const MAX_NAMES = 3;

export const pathLabel = (folder: string) => folder.split("/").join(" / ");
export const folderName = (folder: string) =>
  folder.slice(folder.lastIndexOf("/") + 1);
export const parentOf = (folder: string) =>
  folder.slice(0, Math.max(0, folder.lastIndexOf("/")));

/** Join names as in "Boats, Harbors or 4 others", each only once. */
function eitherOf(all: string[], most = MAX_NAMES): string {
  const names = [...new Set(all)];
  const shown =
    names.length > most
      ? [...names.slice(0, most - 1), `${names.length - most + 1} others`]
      : names;
  const last = shown.at(-1) ?? "";
  return shown.length > 1
    ? `${shown.slice(0, -1).join(", ")} or ${last}`
    : last;
}

function collectionWords(collections: CollectionOption[]): FilterWords {
  const names = eitherOf(collections.map(({ name }) => name));
  return { title: names, phrase: names };
}

function folderWords(folders: string[]): FilterWords {
  const parents = new Set(folders.map(parentOf));
  const [parent = ""] = parents;
  const title = eitherOf(folders.map(folderName));
  const paths = eitherOf(folders.map(pathLabel));
  const detail = parents.size === 1 ? pathLabel(parent) : paths;
  return { title, detail: detail === title ? "" : detail, phrase: `in ${paths}` };
}

function tagWords(tags: string[]): FilterWords {
  const names = eitherOf(tags);
  return { title: names, phrase: `tagged ${names}` };
}

function styleWords(styles: string[]): FilterWords {
  const names = styles.map((name) =>
    name === NO_STYLE ? "no style yet" : name,
  );
  return { title: eitherOf(styles), phrase: eitherOf(names) };
}

function kindWords(kinds: Kind[]): FilterWords {
  const names = kinds.map(kindName);
  return {
    title: eitherOf(names),
    phrase: `only ${eitherOf(kinds.map(kindPhrase))}`,
  };
}

function statusWords(statuses: CurationStatus[]): FilterWords {
  const names = statuses.map(statusName);
  return {
    title: eitherOf(names),
    phrase: eitherOf(names.map((name) => name.toLowerCase())),
  };
}

function artistWords(artists: string[]): FilterWords {
  const names = artists.map((name) =>
    name === UNKNOWN_ARTIST ? "an unknown artist" : name,
  );
  // Four names still fit in the lines under a title.
  return { title: eitherOf(artists), phrase: `by ${eitherOf(names, 4)}` };
}

/** A period as it follows "from". */
function periodWords(period: string): string {
  if (period === UNKNOWN_YEAR) {
    return "an unknown year";
  }
  return /^\d+s$/.test(period)
    ? `the ${period}`
    : period.replace("Before", "before").replace(" and later", " or later");
}

function yearWords(years: string[]): FilterWords {
  // These names sort by time, but for "Before 1600".
  const sorted = [...years].sort(
    (a, b) =>
      Number(b.startsWith("Before")) - Number(a.startsWith("Before")) ||
      a.localeCompare(b, "en"),
  );
  return {
    title: eitherOf(sorted),
    phrase: `from ${eitherOf(sorted.map(periodWords))}`,
  };
}

/**
 * Describe the search and the filters. The first kind that is on gives the title
 * and the others follow under it. A new kind of filter needs one entry here.
 */
function describeFilters(
  filters: FilterState,
): Pick<WallHeading, "title" | "detail"> {
  const {
    selectedCollections,
    selectedFolders,
    selectedTags,
    selectedArtists,
    selectedYears,
    selectedStyles,
    selectedKinds,
    selectedStatuses,
    favoritesOnly,
  } = filters;
  const query = filters.query.trim();
  const words: FilterWords[] = [];
  // What is left to curate, as the Curator's progress opens it, says that first.
  if (selectedStatuses.length > 0) {
    words.push(statusWords(selectedStatuses));
  }
  if (selectedCollections.length > 0) {
    words.push(collectionWords(selectedCollections));
  }
  if (selectedStyles.length > 0) {
    words.push(styleWords(selectedStyles));
  }
  if (selectedFolders.length > 0) {
    words.push(folderWords(selectedFolders));
  }
  if (selectedTags.length > 0) {
    words.push(tagWords(selectedTags));
  }
  if (selectedKinds.length > 0) {
    words.push(kindWords(selectedKinds));
  }
  if (selectedArtists.length > 0) {
    words.push(artistWords(selectedArtists));
  }
  if (selectedYears.length > 0) {
    words.push(yearWords(selectedYears));
  }
  if (favoritesOnly) {
    words.push({ title: "Favorites", phrase: "favorites only" });
  }
  if (query) {
    words.push({ title: `“${query}”`, phrase: `matching “${query}”` });
  }
  const [first, ...others] = words;
  return {
    title: first?.title ?? "",
    detail: [first?.detail, ...others.map(({ phrase }) => phrase)]
      .filter(Boolean)
      .join(", "),
  };
}

/** Everything that matches the filters, as one stretch of wall. */
export function filteredSection(
  filters: FilterState,
  count: number,
): WallSection {
  const { title, detail } = describeFilters(filters);
  return {
    count,
    name: title,
    heading: { title, detail, note: worksLabel(count) },
  };
}

/** One stretch of wall for each folder. */
export function wallSections(sections: FolderSection[]): WallSection[] {
  return sections.map(({ folder, count }) => ({
    count,
    name: folder ? pathLabel(folder) : "Art root",
    heading: folder
      ? {
          title: folderName(folder),
          detail: pathLabel(parentOf(folder)),
          note: worksLabel(count),
        }
      : null,
  }));
}
