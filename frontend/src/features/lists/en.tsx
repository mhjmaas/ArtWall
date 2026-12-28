import type { ReactNode } from "react";
import { english } from "@/lib/language/writing";
import type { ListEntry, ListName } from "./api";
import type { Replacement } from "@/features/lists/proposing/api";

/** What a message can tell of an entry. */
type ToldEntry = Pick<
  ListEntry,
  "name" | "count" | "searches" | "curator_may_use" | "from_files"
>;

const { all, allCounted, counted, languageName, number, plural } = english;

const works = { one: "work", other: "works" };
const searches = { one: "saved search", other: "saved searches" };
const entries = { one: "entry", other: "entries" };
const nouns = {
  styles: { one: "style", other: "styles" },
  tags: { one: "tag", other: "tags" },
  collections: { one: "collection", other: "collections" },
};

const worksOrNone = (count: number) =>
  count > 0 ? counted(count, works) : "no works";

const UNDONE = "This cannot be undone.";
const COMBINED = "Combining them cannot be undone.";

/** What a question says before a change that cannot be undone. */
export interface Question {
  title: string;
  text: string;
  /** Null when there is nothing to change. */
  confirm: string | null;
  cancel: string;
}

/** How many of each list the Curator suggests, and what it looked at. */
export interface SuggestedSizes {
  sizes: Record<ListName, number>;
  seen: number;
  folders: number;
}

export const en = {
  /** How Settings shows the lists. */
  part: {
    name: "Styles, tags and collections",
    note: "What the Curator sorts into",
    title: "What your art is sorted into",
    hint: "The Curator chooses only from these lists. A sentence about what belongs in each helps it choose well.",
  },
  lists: "Lists",
  names: { styles: "Styles", tags: "Tags", collections: "Collections" },
  loading: "Loading the lists…",
  notLoaded: (why: string) => `The lists could not be loaded. ${why}`,
  notSaved: (why: string) => `The change could not be saved. ${why}`,
  count: number,
  fromFiles: "From your files",
  /** Below the name of an entry that has none in the language of Artwall. */
  inLanguage: (language: string) => `In ${languageName(language)}`,
  empty: {
    styles: "No styles yet. Add your own, or bring back the starter lists.",
    tags: "No tags yet. Add your own, or bring back the starter lists.",
    collections:
      "No collections yet. A collection is your own choice of works, such as Quiet Evenings, Guest Room, or Picked by the Kids.",
  },
  add: {
    styles: "Add a style",
    tags: "Add a tag",
    collections: "Add a collection",
  },
  fromScratch: "Start from scratch",
  bringBack: "Bring back the starter lists",
  entry: {
    name: "Name",
    description: "What belongs here",
    descriptionExample: "Say it in a sentence, as you would to a person.",
    /** After emptying "What belongs here", which is a text for each language. */
    emptied: (language: string, others: string[]) => {
      const stays =
        others.length === 1
          ? `The text in ${languageName(others[0])} stays.`
          : "The texts in other languages stay.";
      return `Empty in ${languageName(language)} only. ${stays}`;
    },
    curatorMayUse: "The Curator may use it",
    /** What the switch of an entry does. */
    switched: ({ curator_may_use, from_files }: ToldEntry): string => {
      if (curator_may_use) {
        return "It adds works that fit.";
      }
      return from_files
        ? "It came from your files, so it starts switched off. Only you add works to it."
        : "Only you add works to it.";
    },
    remove: {
      styles: "Remove this style",
      tags: "Remove this tag",
      collections: "Remove this collection",
    },
  },
  /** Asks once whether two entries of a list that got the same name are one. */
  sameName: {
    title: {
      styles: "Two styles have the same name now.",
      tags: "Two tags have the same name now.",
      collections: "Two collections have the same name now.",
    },
    /** How many works have the one of the user, and the one that came with Artwall. */
    yoursAndStarter: (name: string, yours: number, starter: number) =>
      `Your “${name}” has ${worksOrNone(yours)}, and the one from the starter list has ${worksOrNone(starter)}. ${COMBINED}`,
    /** The same when nothing tells whose they are. */
    olderAndNewer: (name: string, older: number, newer: number) =>
      `The older “${name}” has ${worksOrNone(older)}, and the newer one has ${worksOrNone(newer)}. ${COMBINED}`,
    combine: "Combine them",
    keepBoth: "Keep both",
  },
  questions: {
    remove: (list: ListName, entry: ToldEntry): Question => {
      const uses = [
        entry.count > 0 && `on ${counted(entry.count, works)}`,
        entry.searches > 0 && `in ${counted(entry.searches, searches)}`,
      ].filter((use) => use !== false);
      const used = uses.length > 0 ? `It is ${all(uses)}.` : "No work has it.";
      return {
        title: `Remove the ${nouns[list].one} “${entry.name}”?`,
        text: `${used} ${UNDONE}`,
        confirm: "Remove it",
        cancel: "Cancel",
      };
    },
    combine: (entry: ToldEntry, into: ToldEntry): Question => {
      const uses = allCounted(
        [entry.count, works],
        [entry.searches, searches],
      );
      const gets = plural(entry.count + entry.searches, {
        one: "gets",
        other: "get",
      });
      const what = uses
        ? `${uses} ${gets} “${into.name}” instead.`
        : `No work has “${entry.name}”.`;
      return {
        title: `Combine “${entry.name}” with “${into.name}”?`,
        text: `${what} ${UNDONE}`,
        confirm: "Combine them",
        cancel: "Cancel",
      };
    },
    /** Starting from scratch removes what no work has, of one list. */
    fromScratch: (list: ListName, unused: number): Question =>
      unused > 0
        ? {
            title: `Remove the ${counted(unused, nouns[list])} that no work has?`,
            text: "Those on your works stay. This cannot be undone, but you can bring back the starter lists.",
            confirm: "Remove them",
            cancel: "Cancel",
          }
        : {
            title: `Every ${nouns[list].one} is on a work.`,
            text: "Remove them one at a time if you want them gone.",
            confirm: null,
            cancel: "Close",
          },
    /** Using the Curator's suggestion changes many entries at once. */
    replace: ({
      added,
      removed,
      described,
      kept_used: used,
      kept_yours: yours,
    }: Replacement): Question => {
      const are = { one: "is", other: "are" };
      const changes = [
        added > 0 && `${counted(added, entries)} ${plural(added, are)} added`,
        removed > 0 &&
          `${counted(removed, entries)} that no work has ${plural(removed, are)} removed`,
        described > 0 &&
          `${counted(described, entries)} ${plural(described, { one: "gets", other: "get" })} a new description`,
      ].filter((change) => change !== false);
      const kept = [
        used > 0 && `${counted(used, entries)} that your works have`,
        yours > 0 &&
          `${used > 0 ? number(yours) : counted(yours, entries)} that you made or changed`,
      ].filter((stays) => stays !== false);
      const changed =
        changes.length > 0
          ? `${all(changes)}.`
          : "No entry is added or removed.";
      const stay = kept.length > 0 ? ` Kept as they are: ${all(kept)}.` : "";
      return {
        title: "Use these lists?",
        text: `${changed}${stay} ${UNDONE}`,
        confirm: "Use them",
        cancel: "Cancel",
      };
    },
  },
  /** Having the Curator suggest lists. */
  asking: {
    offer: "Ask the Curator for suggestions",
    stop: "Stop, and keep the lists",
    /** What puts the suggestion aside. */
    keep: "Keep the lists as they are",
    canSuggest: "Your model can suggest lists that fit your art.",
    how: "It looks through your folders and pictures first.",
    notStarted: (why: string) => `The Curator could not start. ${why}`,
    notStopped: (why: string) => `The Curator could not be stopped. ${why}`,
    notLoaded: (why: string) =>
      `What the Curator suggested could not be loaded. ${why}`,
    notPutAside: (why: string) =>
      `The suggestion could not be put aside. ${why}`,
    notDismissed: (why: string) =>
      `The suggestion could not be dismissed. ${why}`,
  },
  /** How far the Curator is while it studies the art. */
  progress: {
    title: "The Curator is studying your art",
    about: "It decides how much to look at, and covers most of your art.",
    /** Only a screen reader tells the first words, and the last ones are smaller. */
    folders: (
      seen: number,
      folders: number,
      unseen: (words: string) => ReactNode,
      small: (words: string) => ReactNode,
    ) => (
      <>
        {unseen("Looked at ")}
        {number(seen)} {small(`of ${number(folders)} folders`)}
      </>
    ),
    share: (percent: number) => `${percent} percent of the folders`,
    works: (count: number, percent: number) =>
      `${counted(count, works)} looked at, in folders that hold ${percent}% of your art`,
    justNow: "Just now",
    steps: "Latest steps",
    starting: "Starting…",
  },
  /** Looking through the lists that the Curator suggests. */
  review: {
    title: "The Curator’s suggestion",
    about: ({ sizes, seen, folders }: SuggestedSizes) =>
      `${all([
        counted(sizes.styles, nouns.styles),
        counted(sizes.tags, nouns.tags),
        counted(sizes.collections, nouns.collections),
      ])}, from ${number(seen)} of your ${number(folders)} folders. Remove what you do not want.`,
    lists: "Suggested lists",
    entries: "Suggested entries",
    empty: {
      styles: "It suggests no styles.",
      tags: "It suggests no tags.",
      collections: "It suggests no collections.",
    },
    starter: "Starter",
    new: "New",
    edit: "Edit",
    done: "Done",
    /** The starter entries that it left out. */
    leftOut: (names: string[]) =>
      `Left out from the starter lists: ${names.join(", ")}.`,
    keepsAll: {
      styles: "It keeps every starter style.",
      tags: "It keeps every starter tag.",
      collections: "Collections never come from the starter lists.",
    },
    putBack: "Put them back",
    /** The reason of an entry that the user put back. */
    reasonPutBack: "Put back from the starter lists",
    arePutBack: (names: string[]) => `Put back: ${names.join(", ")}.`,
    use: "Use these lists",
    foot: "Entries that your works have, and those that you made or changed, stay. You can change everything later.",
    notCompared: "What the lists would become could not be worked out.",
  },
  /** What later suggestions add to a list. */
  suggestions: {
    name: "The Curator’s suggestions",
    suggests: {
      styles: (name: string) => `The Curator suggests a style: ${name}.`,
      tags: (name: string) => `The Curator suggests a tag: ${name}.`,
      collections: (name: string) =>
        `The Curator suggests a collection: ${name}.`,
    },
    /** Why, when the Curator said nothing itself. */
    fits: (list: ListName, count: number) =>
      list === "styles"
        ? `${counted(count, works)} ${plural(count, { one: "fits", other: "fit" })} none of yours well.`
        : `It fits ${counted(count, works)}.`,
    add: "Add it",
    dismiss: "No, thanks",
  },
};
