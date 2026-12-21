/** What the lists say about themselves, and what they ask before changing works. */

import { LIST_NAMES, type ListEntry, type ListName } from "./api";
import type { Replacement } from "./proposalApi";

export const LIST_WORDS: Record<ListName, { name: string; one: string }> = {
  styles: { name: "Styles", one: "style" },
  tags: { name: "Tags", one: "tag" },
  collections: { name: "Collections", one: "collection" },
};

/** Ideas for the first collections, which are not entries themselves. */
export const COLLECTION_IDEAS = "Quiet Evenings, Guest Room, or Picked by the Kids";

export const UNDONE = "This cannot be undone.";

export const count = (number: number) => number.toLocaleString("en-US");

const works = (number: number) =>
  `${count(number)} ${number === 1 ? "work" : "works"}`;

const searches = (number: number) =>
  `${count(number)} saved ${number === 1 ? "search" : "searches"}`;

/** What the switch of an entry does. */
export function switchText(entry: ListEntry): string {
  if (entry.curator_may_use) {
    return "It adds works that fit.";
  }
  return entry.from_files
    ? "It came from your files, so it starts switched off. Only you add works to it."
    : "Only you add works to it.";
}

export interface Question {
  title: string;
  text: string;
  confirm: string | null;
  cancel: string;
}

export function removeQuestion(list: ListName, entry: ListEntry): Question {
  const uses = [
    entry.count && `on ${works(entry.count)}`,
    entry.searches && `in ${searches(entry.searches)}`,
  ].filter(Boolean);
  return {
    title: `Remove the ${LIST_WORDS[list].one} “${entry.name}”?`,
    text: `${uses.length ? `It is ${uses.join(" and ")}.` : "No work has it."} ${UNDONE}`,
    confirm: "Remove it",
    cancel: "Cancel",
  };
}

export function combineQuestion(entry: ListEntry, into: ListEntry): Question {
  const uses = [
    entry.count && works(entry.count),
    entry.searches && searches(entry.searches),
  ].filter(Boolean);
  const total = entry.count + entry.searches;
  const what = uses.length
    ? `${uses.join(" and ")} ${total === 1 ? "gets" : "get"} “${into.name}” instead.`
    : `No work has “${entry.name}”.`;
  return {
    title: `Combine “${entry.name}” with “${into.name}”?`,
    text: `${what} ${UNDONE}`,
    confirm: "Combine them",
    cancel: "Cancel",
  };
}

/** Starting from scratch removes what no work has, of one list. */
export function scratchQuestion(list: ListName, unused: number): Question {
  const { name, one } = LIST_WORDS[list];
  return unused
    ? {
        title: `Remove the ${count(unused)} ${unused === 1 ? one : name.toLowerCase()} that no work has?`,
        text: "Those on your works stay. This cannot be undone, but you can bring back the starter lists.",
        confirm: "Remove them",
        cancel: "Cancel",
      }
    : {
        title: `Every ${one} is on a work.`,
        text: "Remove them one at a time if you want them gone.",
        confirm: null,
        cancel: "Close",
      };
}

const entries = (number: number) =>
  `${count(number)} ${number === 1 ? "entry" : "entries"}`;

/** How many styles, tags, and collections, as in "52 styles, 96 tags and 1
 * collection". */
export function listSizes(sizes: Record<ListName, number>): string {
  return together(
    LIST_NAMES.map((list) => {
      const { name, one } = LIST_WORDS[list];
      return `${count(sizes[list])} ${sizes[list] === 1 ? one : name.toLowerCase()}`;
    }),
  );
}

/** Say a few things in one sentence: "a, b and c". */
function together(parts: string[]): string {
  return parts.length > 1
    ? `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`
    : (parts[0] ?? "");
}

/** Using the Curator's suggestion changes many entries at once, so it asks. */
export function replaceQuestion(replacement: Replacement): Question {
  const { added, removed, described, kept_used: used, kept_yours: yours } =
    replacement;
  const are = (number: number) => (number === 1 ? "is" : "are");
  const changes = [
    added ? `${entries(added)} ${are(added)} added` : "",
    removed ? `${entries(removed)} that no work has ${are(removed)} removed` : "",
    described
      ? `${entries(described)} ${described === 1 ? "gets" : "get"} a new description`
      : "",
  ].filter(Boolean);
  const kept = [
    used ? `${entries(used)} that your works have` : "",
    yours ? `${used ? count(yours) : entries(yours)} that you made or changed` : "",
  ].filter(Boolean);
  const changed = changes.length
    ? `${together(changes)}.`
    : "No entry is added or removed.";
  const stay = kept.length ? ` Kept as they are: ${together(kept)}.` : "";
  return {
    title: "Use these lists?",
    text: `${changed.charAt(0).toUpperCase()}${changed.slice(1)}${stay} ${UNDONE}`,
    confirm: "Use them",
    cancel: "Cancel",
  };
}
