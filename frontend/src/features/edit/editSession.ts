/** One time that the form with details is open. */

import type { Problems, SingleField } from "@/lib/completeArtwork";
import { inOrder } from "@/lib/sortOrder";
import type { KnownNames } from "./editRules";
import { draftOf, type Draft, type FormStart } from "./formStart";
import { NO_FILLS, type FormValues } from "./foundValues";
import { nameKey } from "@/lib/searchText";
import type { LoadedOptions } from "@/hooks/useFilterOptions";
import { UNKNOWN_ARTIST } from "@/lib/wallState";

/** What somebody else changed, in a field that the user changed too. */
export type ChangedElsewhere = Partial<Record<SingleField, string>>;

export interface Session extends FormValues {
  start: FormStart;
  /** What the user started from, which is older when it goes on with a draft. */
  before: Draft;
  /** What was changed elsewhere since the draft that it goes on with. */
  elsewhere: ChangedElsewhere;
  /** Problems show once the user has tried to save. */
  tried: boolean;
  /** What the server did not accept, until the field changes. */
  refused: Problems;
  saving: boolean;
  error: string | null;
}

/** What goes into the form to go on with what was in it before. */
export type Resumed = Pick<
  Session,
  "draft" | "fills" | "before" | "elsewhere"
>;

export function newSession(start: FormStart): Session {
  return {
    start,
    before: draftOf(start),
    draft: draftOf(start),
    fills: NO_FILLS,
    elsewhere: {},
    tried: false,
    refused: {},
    saving: false,
    error: null,
  };
}

/** The field that a part of the form belongs to. */
function fieldOf(part: string): string {
  switch (part) {
    case "newTag":
      return "tags";
    case "newCollection":
      return "collections";
    default:
      return part;
  }
}

/** Change what is in the form, unless it is being saved. */
export function changeSession(
  session: Session,
  change: (values: FormValues) => FormValues,
): Session {
  if (session.saving) {
    return session;
  }
  const { draft, fills } = change(session);
  const changed = new Set(
    Object.entries(draft)
      .filter(([part, value]) => value !== session.draft[part as keyof Draft])
      .map(([part]) => fieldOf(part)),
  );
  const refused: Problems = Object.fromEntries(
    Object.entries(session.refused).filter(([field]) => !changed.has(field)),
  );
  return { ...session, draft, fills, refused, error: null };
}

/** The names that a user may choose from, by how often they are used. */
export function knownNames({ options }: LoadedOptions): KnownNames {
  const names = (choices: { name: string; count: number }[] = []) => {
    const byKey = new Map<string, string>();
    for (const { name } of inOrder(choices, "count")) {
      const key = nameKey(name);
      byKey.set(key, byKey.get(key) ?? name);
    }
    return [...byKey.values()];
  };
  return {
    artists: names(options?.artists).filter((name) => name !== UNKNOWN_ARTIST),
    styles: options?.style_choices ?? [],
    tags: options?.tag_choices ?? [],
    collections: options?.collection_choices ?? [],
  };
}
