/** How a filter writes an artist or a style, in addresses and saved searches. Each is a
 * name, or stands for the works without one. The server writes them in the same way in
 * artworks/name_filters.py. It splits an old word in two values before it reads one,
 * and here filteredName reads the old word itself. */

import { nameKey } from "./searchText";

/** Stands for the works that have no artist, or no style. */
export const NONE = "~none";

// Comes before a name that would mean something else by itself.
const LITERALLY = "~~";

export type NameField = "artist" | "style";

// What stood for the works without a name before there were codes. It also finds the
// works that have these very words as a name, which only the server can tell. So an old
// address keeps them until that filter is taken off.
const OLD_WORDS: Record<NameField, string> = {
  artist: "Artist unknown",
  style: "No style yet",
};

function isOldWord(field: NameField, value: string): boolean {
  return nameKey(value) === nameKey(OLD_WORDS[field]);
}

/** What filters by this very name, or by works without one. */
export function filterValue(field: NameField, name: string | null): string {
  if (name === null) {
    return NONE;
  }
  return name.startsWith("~") || isOldWord(field, name)
    ? LITERALLY + name
    : name;
}

/** The name that a value filters by, or null for works without one. */
export function filteredName(field: NameField, value: string): string | null {
  if (value === NONE || isOldWord(field, value)) {
    return null;
  }
  return value.startsWith(LITERALLY) ? value.slice(LITERALLY.length) : value;
}

/** What the spellings of one filter have in common. It is null for works without a
 * name, and empty for what is no name. */
export function filterKey(field: NameField, value: string): string | null {
  const name = filteredName(field, value);
  return name === null ? null : nameKey(name);
}
