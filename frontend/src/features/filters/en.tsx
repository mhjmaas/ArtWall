import type { ReactNode } from "react";
import type { ListedKind } from "@/features/filters/lib/filterChoices";
import { english } from "@/lib/language/writing";

const { counted, number } = english;

/** What there can be none of, or more than fit. */
const NOUNS: Record<ListedKind, string> = {
  collections: "collections",
  folders: "folders",
  artists: "artists",
  styles: "styles",
  years: "years",
  tags: "tags",
};

export const en = {
  drawer: "Artwork filters",
  title: "Filters",
  close: "Close filters",
  loading: "Loading filters…",
  notLoaded: (why: string) => `The filters could not be loaded. ${why}`,
  tabs: {
    name: "Kind of filter",
    names: {
      matches: "Matches",
      collections: "Collections",
      folders: "Folders",
      artists: "Artists",
      styles: "Styles",
      years: "Years",
      tags: "Tags",
      status: "Kind and status",
    },
  },
  order: { count: "Most works first", name: "Sorted A to Z" },
  /** The filters that are on. */
  active: {
    title: "Active filters",
    remove: (name: string) => `Remove filter ${name}`,
    showAll: (count: number) => `Show all ${number(count)} filters`,
    count: (count: number) =>
      counted(count, { one: "filter", other: "filters" }),
  },
  search: "Search artwork by title, artist, or path",
  matches: {
    title: (words: string) => `Anything matching “${words}”`,
    titles: "Titles",
    kind: "Kind",
    curation: "Curation",
    all: (count: number) => `All ${number(count)}`,
    showAll: (count: number, listed: ListedKind) =>
      `Show all ${number(count)} ${NOUNS[listed]}`,
    titlesNotLoaded: (why: string) => `The titles could not be loaded. ${why}`,
    lookingForTitles: "Looking for titles…",
    none: (words: string) =>
      `Nothing is called “${words}”. The wall also looks in the names of files and folders.`,
  },
  options: {
    none: (listed: ListedKind) => `No ${NOUNS[listed]} yet.`,
    noneMatch: (listed: ListedKind, words: string) =>
      `No ${NOUNS[listed]} match “${words}”. The wall still searches titles, artists, and folders.`,
    favorites: "Favorites only",
    savedSearch: "Saved search",
    open: (name: string) => `Open ${name}`,
    /** For screen readers: where it is, how many works it has, and whether it is on
     * because of the folder around it. */
    about: (count: number, path: string | undefined, included: boolean) =>
      [
        path && `in ${path}`,
        counted(count, { one: "work", other: "works" }),
        included && "included with the folder around it",
      ]
        .filter(Boolean)
        .join(", "),
  },
  folders: {
    inside: (name: string) => `Folders in ${name}`,
    allIncluded: "All included",
  },
  clear: "Clear",
  curate: "Curate these",
  saving: {
    start: "Save as collection",
    name: "Collection name",
    save: "Save",
    cancel: "Cancel",
    saved: (name: string) => `Saved “${name}” to the collections.`,
    notSaved: (why: string) => `It could not be saved. ${why}`,
    taken: (name: string, replace: (words: string) => ReactNode) => (
      <>
        A saved search named “{name}” exists already. Choose another name, or{" "}
        {replace("replace it")}
      </>
    ),
    obstacles: {
      favorites: "Favorites cannot be part of a saved collection.",
      "saved-search": "A saved search cannot be part of another one.",
      untranslated:
        "What could not be translated changes by itself, so it cannot be saved.",
    },
  },
  deleting: {
    start: "Delete saved search",
    question: (name: string) => `Delete the saved search “${name}”?`,
    worksStay: "Its artworks stay.",
    confirm: "Delete",
    keep: "Keep",
    deleted: (name: string) => `Deleted “${name}”.`,
    notDeleted: (name: string, why: string) =>
      `“${name}” could not be deleted. ${why}`,
  },
};
