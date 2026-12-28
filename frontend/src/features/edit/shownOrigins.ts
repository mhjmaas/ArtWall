/** Where the values in the form came from, as its fields tell it. */

import type { ShownOrigin } from "@/components/EditField";
import type { NameField, Origin, SingleField } from "@/lib/completeArtwork";
import { nameKey } from "@/lib/searchText";
import type { FormStart } from "./formStart";
import type { Fills } from "@/features/edit/found/foundValues";
import type { EditWords } from "./messages";

const USER: Origin = { type: "user" };

/** Tell where the value in a field came from. Null when nobody filled it in. */
export function fieldOrigin(
  start: FormStart,
  field: SingleField,
  changed: boolean,
  words: EditWords,
): ShownOrigin | null {
  const origin = start.origins[field];
  return changed
    ? { name: words.origin(USER) }
    : origin && { name: words.origin(origin), link: origin.link };
}

/** Name where the tags or the collections came from, each origin once. */
export function namesOrigin(
  start: FormStart,
  field: NameField,
  names: string[],
  found: Fills["tags"],
  words: EditWords,
): ShownOrigin | null {
  const origins = start.origins[field];
  if (names.length > 0) {
    const from = names.map((name) =>
      words.origin(origins[name] ?? found.get(nameKey(name))?.origin ?? USER),
    );
    return { name: words.origins([...new Set(from)]) };
  }
  const cleared =
    start.values[field].length > 0 || start.removed[field].length > 0;
  return cleared ? { name: words.origin(USER) } : null;
}
