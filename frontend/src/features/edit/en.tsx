import type { ReactNode } from "react";
import type { Origin } from "@/lib/completeArtwork";
import { named, opening } from "@/lib/language/sources/en";
import { english } from "@/lib/language/writing";

const { all, counted, languageName, number, plural } = english;

/** What the form took from a result. */
export interface TakenCounts {
  fields: number;
  tags: number;
}

export const en = {
  lookItUp: "Look it up",
  lookAgain: "Look again",
  closeLookup: "Close lookup",
  fields: {
    title: "Title",
    year: "Year",
    artist: "Artist",
    style: "Style",
    kind: "Kind",
    description: "Description",
    tags: "Tags",
    collections: "Collections",
  },
  /** In a field that is empty. */
  empty: {
    title: "No title yet",
    year: "Unknown",
    artist: "Unknown",
    description: "What is worth knowing about this picture?",
    tags: "Add a tag",
    collections: "Add to a collection",
  },
  suggestions: "Suggestions",
  addTag: (name: string) => `Add tag “${name}”`,
  addCollection: (name: string) => `Add collection “${name}”`,
  addStyle: (name: string) => `Add style “${name}”`,
  removeTag: (name: string) => `Remove tag ${name}`,
  removeCollection: (name: string) => `Remove from ${name}`,
  /** The kind of a picture that has none of its own. */
  asItsFolder: "As its folder",
  /** Who tells its kind then. */
  kindFrom: { folder: "Its folder", "earlier-folder": "Its earlier folder" },
  origin: (origin: Origin) => {
    switch (origin.type) {
      case "file":
        return "Your file";
      case "user":
        return "You";
      case "curator":
        return "Curator";
      case "source":
        return origin.name ?? "Another source";
    }
  },
  /** Where a text came from that the Curator made from the one in another language. */
  translated: "Translated by the Curator",
  /** The same, for one that is right in this language too. */
  kept: "Kept by the Curator",
  /** Where a text came from, when it is not in the language of the form. A narrow field
   * cuts off the origin, and never the language. */
  inLanguage: (
    language: string,
    origin: string,
    cutOff: (origin: string) => ReactNode,
  ) => (
    <>
      {cutOff(origin)}
      <span>, in {languageName(language)}</span>
    </>
  ),
  /** Of the tags or collections, each origin once. */
  origins: (names: string[]) => names.join(", "),
  /** Under a field that was filled in. */
  from: (origin: Origin) => {
    switch (origin.type) {
      case "file":
        return "From your file";
      case "user":
        return "From you";
      case "curator":
        return "From the Curator";
      case "source":
        return `From ${origin.name ? named(origin.name) : "another source"}`;
    }
  },
  /** Under a title or a description that was found, when the source has none in the
   * language of the form. */
  onlyIn: (language: string) => `In ${languageName(language)}`,
  use: "Use",
  useFound: {
    title: "Use this title",
    year: "Use this year",
    artist: "Use this artist",
    style: "Use this style",
    description: "Use this description",
  },
  newStyle: "Not in your styles yet. Using it adds it.",
  undo: "Undo",
  undoField: {
    title: "Undo title",
    year: "Undo year",
    artist: "Undo artist",
    style: "Undo style",
    description: "Undo description",
  },
  /** What somebody else saved in a field that the user changed too. */
  elsewhere: {
    note: "Changed since your edit. Saving replaces it with yours.",
    empty: "Empty",
    use: {
      title: "Use the saved title",
      year: "Use the saved year",
      artist: "Use the saved artist",
      style: "Use the saved style",
      kind: "Use the saved kind",
      description: "Use the saved description",
    },
  },
  /** Below the artist, once another name was typed for the one that the work had. */
  sameArtist: {
    ask: (artist: string) => `Same artist as ${artist}?`,
    yes: "Yes, the same",
    /** The typed name is one that the artist has already. */
    calledSo: (artist: string, language: string) =>
      `Artwall calls this artist ${artist} in ${languageName(language)}.`,
    useName: "Use this name",
    /** After pressing either, with the work itself among them. */
    allGetIt: (works: number, language: string) =>
      plural(works, {
        one: `This work gets this name in ${languageName(language)}.`,
        other: `All ${number(works)} works get this name in ${languageName(language)}.`,
      }),
    /** The same, when the typed name is that of another artist. */
    becomeOne: (more: number) => {
      const works = counted(more, {
        one: "more work gets",
        other: "more works get",
      });
      return more === 0
        ? "They become one artist. This cannot be undone after saving."
        : `They become one artist, and ${works} this name. This cannot be undone after saving.`;
    },
    /** The other artist shows another name than the one that was typed. */
    becomeOneCalled: (more: number, name: string) => {
      const works = counted(more, {
        one: "more work gets",
        other: "more works get",
      });
      return more === 0
        ? `They become one artist, called ${name}. This cannot be undone after saving.`
        : `They become one artist, and ${works} the name ${name}. This cannot be undone after saving.`;
    },
  },
  foundTags: {
    name: "Found tags",
    add: (tag: string) => `Add tag ${tag}`,
    showAll: (count: number) => `Show all ${number(count)}`,
  },
  /** What the result that was picked has, and what the form took from it. */
  result: {
    taken: ({ fields, tags }: TakenCounts, source: string) => {
      const from = `from ${named(source)}.`;
      const inFields = `${counted(fields, { one: "field", other: "fields" })} filled in`;
      const asTags = `${counted(tags, { one: "tag", other: "tags" })} added`;
      if (fields === 0) {
        return `${asTags} ${from}`;
      }
      return tags === 0
        ? `${inFields} ${from}`
        : `${inFields} and ${asTags} ${from}`;
    },
    nothingTaken: "Nothing filled in yet.",
    nothingOfThisTaken: "Nothing of this result filled in yet.",
    notSaved: "Not saved yet.",
    differs: (values: number, source: string) =>
      values === 1
        ? `${opening(source)} has one value that differs from yours.`
        : `${opening(source)} has ${number(values)} values that differ from yours.`,
    matches: (source: string) => `Your details now match ${named(source)}.`,
    nothingDiffers: (source: string) =>
      `${opening(source)} has nothing that differs from yours.`,
    tagsLeft: "Its tags are under Tags, to add one at a time.",
    fillEmpty: (count: number) =>
      count === 1
        ? "Fill the empty field"
        : `Fill the ${number(count)} empty fields`,
    useAll: "Use everything found",
    undoAll: "Undo all",
  },
  back: "Back",
  save: "Save details",
  saved: "Details saved.",
  /** After a source told that artists with these names are the same person. */
  savedAsOneArtist: (names: string[]) =>
    `Details saved. ${all(names)} are one artist now.`,
  noChanges: "No changes yet",
  gone: "This artwork is no longer in your art folder, so its details cannot be saved.",
  notSaved: (why: string) =>
    `The details could not be saved. Try again. ${why}`,
  styleNotAdded: (why: string) => `The style could not be added. ${why}`,
  noNames: "Existing names cannot be suggested at the moment.",
  /** Changes from before, which were not saved. */
  draft: {
    title: "Go on with your changes?",
    text: (count: number) =>
      `You made ${counted(count, { one: "change", other: "changes" })} here before, and did not save ${plural(count, { one: "it", other: "them" })}.`,
    /** When Artwall was in another language then. */
    textIn: (count: number, language: string) =>
      `You made ${counted(count, { one: "change", other: "changes" })} here before, in ${languageName(language)}, and did not save ${plural(count, { one: "it", other: "them" })}.`,
    goOn: "Go on",
    drop: (count: number) =>
      plural(count, { one: "Drop it", other: "Drop them" }),
  },
};
