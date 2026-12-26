/** Where the values in the form came from, as its fields tell it. */

import type { ShownOrigin } from "@/components/EditField";
import type { NameField, Origin, SingleField } from "@/lib/completeArtwork";
import { nameKey } from "@/lib/searchText";
import type { FormStart } from "./formStart";
import type { Fills } from "./foundValues";

const FILE = "Your file";
const USER = "You";
const CURATOR = "Curator";

export function originName(origin: Origin): string {
  switch (origin.type) {
    case "file":
      return FILE;
    case "user":
      return USER;
    case "curator":
      return CURATOR;
    case "source":
      return origin.name ?? "Another source";
  }
}

/** Say where a value that was filled in came from. */
export function fromWords(source: string): string {
  switch (source) {
    case USER:
      return "From you";
    case FILE:
      return "From your file";
    case CURATOR:
      return "From the Curator";
    default:
      return `From ${source}`;
  }
}

/** Tell where the value in a field came from. Null when nobody filled it in. */
export function fieldOrigin(
  start: FormStart,
  field: SingleField,
  changed: boolean,
): ShownOrigin | null {
  const origin = start.origins[field];
  return changed
    ? { name: USER }
    : origin && { name: originName(origin), link: origin.link };
}

/** Name where the tags or the collections came from, each origin once. */
export function namesOrigin(
  start: FormStart,
  field: NameField,
  names: string[],
  found: Fills["tags"] = new Map(),
): ShownOrigin | null {
  const origins = start.origins[field];
  if (names.length > 0) {
    const from = names.map((name) =>
      origins[name]
        ? originName(origins[name])
        : (found.get(nameKey(name))?.source ?? USER),
    );
    return { name: [...new Set(from)].join(", ") };
  }
  const cleared =
    start.values[field].length > 0 || start.removed[field].length > 0;
  return cleared ? { name: USER } : null;
}
