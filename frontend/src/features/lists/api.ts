/** The lists of styles, tags, and collections that a user sorts their art into. */

import { requestValidated } from "@/lib/api";
import type { Language } from "@/lib/language/language";
import {
  isCount,
  isNullableNumber,
  isNullableString,
  isRecord,
  isStringArray,
} from "@/lib/guards";
import { isOtherName, type OtherName } from "@/lib/nameMatches";

const ADDRESS = "/api/lists";

export type ListName = "styles" | "tags" | "collections";

export const LIST_NAMES: ListName[] = ["styles", "tags", "collections"];

/** Make a value for each list. */
export function byList<T>(make: (list: ListName) => T): Record<ListName, T> {
  return {
    styles: make("styles"),
    tags: make("tags"),
    collections: make("collections"),
  };
}

/** A style, tag, or collection, with how much uses it. */
export interface ListEntry {
  /** Tells it apart from another one, also when both show the same name. */
  id: number;
  name: string;
  /** That of the name, when there is none in the language of Artwall. */
  language: string | null;
  /** What belongs here, in a sentence. Empty when the user has not said. */
  description: string;
  /** As that of the name. */
  description_language: string | null;
  /** The other languages that still say something once the description is emptied. */
  other_descriptions: string[];
  /** What tells it apart from another entry that shows the same name. */
  other_name: OtherName | null;
  /** The ID of an older entry of the same name to combine it with, if a user wants. Null
   * without one, and for two that a user keeps apart. */
  combine_into: number | null;
  /** Its name came with Artwall. */
  from_starter_list: boolean;
  curator_may_use: boolean;
  /** It came from sidecars or keywords in the pictures. */
  from_files: boolean;
  /** The works that have it. */
  count: number;
  /** The saved searches that filter by it. */
  searches: number;
}

export type Lists = Record<ListName, ListEntry[]>;

function isListEntry(value: unknown): value is ListEntry {
  return (
    isRecord(value) &&
    typeof value.id === "number" &&
    typeof value.name === "string" &&
    isNullableString(value.language) &&
    typeof value.description === "string" &&
    isNullableString(value.description_language) &&
    isStringArray(value.other_descriptions) &&
    (value.other_name === null || isOtherName(value.other_name)) &&
    isNullableNumber(value.combine_into) &&
    typeof value.from_starter_list === "boolean" &&
    typeof value.curator_may_use === "boolean" &&
    typeof value.from_files === "boolean" &&
    isCount(value.count) &&
    isCount(value.searches)
  );
}

export function isLists(value: unknown): value is Lists {
  return (
    isRecord(value) &&
    LIST_NAMES.every((name) => {
      const entries = value[name];
      return Array.isArray(entries) && entries.every(isListEntry);
    })
  );
}

function send(address: string, method: string, body?: object): Promise<Lists> {
  return requestValidated(
    address,
    {
      method,
      headers: { "Content-Type": "application/json" },
      body: body && JSON.stringify(body),
    },
    isLists,
  );
}

export function requestLists(signal: AbortSignal): Promise<Lists> {
  return requestValidated(ADDRESS, { signal }, isLists);
}

export function addEntry(list: ListName, name: string): Promise<Lists> {
  return send(`${ADDRESS}/${list}`, "POST", { name });
}

/** Change what belongs in an entry, or whether the Curator may use it. */
export function describeEntry(
  list: ListName,
  { id }: ListEntry,
  about: {
    description?: string;
    /** That of the description. */
    language?: Language;
    curator_may_use?: boolean;
  },
): Promise<Lists> {
  return send(`${ADDRESS}/${list}`, "PATCH", { id, ...about });
}

/** Give an entry another name everywhere. */
export function renameEntry(
  list: ListName,
  { id }: ListEntry,
  to: string,
  /** That of the new name. */
  language: Language,
): Promise<Lists> {
  return send(`${ADDRESS}/${list}/rename`, "POST", { id, to, language });
}

/** Let an entry go on as another one everywhere. */
export function combineEntries(
  list: ListName,
  { id }: ListEntry,
  into: ListEntry,
): Promise<Lists> {
  return send(`${ADDRESS}/${list}/combine`, "POST", { id, into: into.id });
}

/** Never ask again whether two entries of the same name are one. */
export function keepBoth(
  list: ListName,
  { id }: ListEntry,
  other: ListEntry,
): Promise<Lists> {
  return send(`${ADDRESS}/${list}/keep-both`, "POST", { id, into: other.id });
}

export function removeEntry(list: ListName, { id }: ListEntry): Promise<Lists> {
  return send(`${ADDRESS}/${list}?id=${id}`, "DELETE");
}

/** Remove the entries of a list that no work has. */
export function removeUnused(list: ListName): Promise<Lists> {
  return send(`${ADDRESS}/${list}/unused`, "DELETE");
}

/** Add the starter entries that are missing. */
export function bringBackStarterLists(): Promise<Lists> {
  return send(`${ADDRESS}/starter`, "POST");
}
