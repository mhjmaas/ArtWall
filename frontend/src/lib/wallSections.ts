/** The stretches of wall, and the words painted at the start of each. */

import type { NameLanguages, SectionSummary } from "./api";
import { folderName, parentOf, pathLabel } from "./folderPaths";
import { headingFilters, type HeadingFilter } from "./headingFilters";
import { sectionName } from "./labels";
import type { SharedMessages } from "./language/messages";
import type { WallQuery } from "./wallState";

export interface WallHeading {
  title: string;
  /** That of the title, when it is not the one of Artwall. */
  language?: string;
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

/** What goes under the title when that has the names of the folders. */
function aroundFolders(
  folders: string[],
  { headings }: SharedMessages,
): string {
  const parents = new Set(folders.map(parentOf));
  const [parent = ""] = parents;
  return parents.size === 1 ? pathLabel(parent) : headings.folders(folders);
}

/** Give the art root's own artwork, which no folder names, the words of the filters.
 * The first kind that is on gives the title and the others follow under it. */
function rootHeading(
  [first, ...others]: HeadingFilter[],
  words: SharedMessages,
): Omit<WallHeading, "note"> | null {
  if (!first) {
    return null;
  }
  const title = words.headings.title(first);
  const around =
    first.by === "folder" ? aroundFolders(first.chosen, words) : "";
  return {
    title,
    detail: words.headings.under(around === title ? "" : around, others),
  };
}

/** Everything that hangs, one stretch of wall after another. */
export function wallSections(
  sections: SectionSummary[],
  { filters, group }: WallQuery,
  words: SharedMessages,
  languages: NameLanguages = {},
): WallSection[] {
  const { headings, labels, works } = words;
  const others = headingFilters(filters, group);
  const inFolders = group === "folder";
  const atRoot = inFolders
    ? rootHeading(headingFilters(filters, null), words)
    : null;
  return sections.map(({ key, name: ownName, count }) => {
    const name = sectionName({ key, name: ownName }, group, labels);
    const note = works(count);
    if (inFolders && !name) {
      return {
        count,
        name: atRoot?.title ?? labels.artRoot,
        heading: atRoot && { ...atRoot, note },
      };
    }
    return {
      count,
      name: inFolders ? pathLabel(name) : name,
      heading: {
        title: inFolders ? folderName(name) : name,
        language: ownName === null ? undefined : languages[ownName],
        detail: headings.under(
          inFolders ? pathLabel(parentOf(name)) : "",
          others,
        ),
        note,
      },
    };
  });
}
