/** One time that the form with details is open. */

import type { Problems, SingleField } from "@/lib/completeArtwork";
import type { Language } from "@/lib/language/language";
import type { AlsoCalled } from "@/lib/nameMatches";
import { inOrder } from "@/lib/sortOrder";
import type { KnownList, KnownNames } from "./editRules";
import { draftOf, type Draft, type FormStart } from "./formStart";
import {
  NO_FILLS,
  type Fill,
  type FormValues,
} from "@/features/edit/found/foundValues";
import { nameKey } from "@/lib/searchText";
import type { LoadedOptions } from "@/hooks/useFilterOptions";
import type { EntryChoice } from "@/lib/filterOptions";

/** What somebody else changed, in a field that the user changed too. */
export type ChangedElsewhere = Partial<Record<SingleField, string>>;

export interface Session extends FormValues {
  /** That of Artwall when the form opened. What is typed is saved in it, whatever
   * Artwall is switched to meanwhile. */
  language: Language;
  start: FormStart;
  /** What the user started from, which is older when it goes on with a draft. */
  before: Draft;
  /** What was changed elsewhere since the draft that it goes on with. */
  elsewhere: ChangedElsewhere;
  /** Problems show once the user has tried to save. */
  tried: boolean;
  /** What the server did not accept, until the field changes. */
  refused: Problems;
  /** Why a new style could not join the list, until another is chosen. */
  styleError: Error | null;
  saving: boolean;
  /** Why it was not saved, when no field tells it. */
  failure: Error | null;
}

/** What goes into the form to go on with what was in it before. */
export type Resumed = Pick<Session, "draft" | "fills" | "before" | "elsewhere">;

/** The same, with the language in which it was typed, and what a form in that starts
 * from. */
export type ResumedForm = Resumed & Pick<Session, "language" | "start">;

export function newSession(start: FormStart, language: Language): Session {
  return {
    language,
    start,
    before: draftOf(start),
    draft: draftOf(start),
    fills: NO_FILLS,
    elsewhere: {},
    tried: false,
    refused: {},
    styleError: null,
    saving: false,
    failure: null,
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
  return {
    ...session,
    draft,
    fills,
    refused,
    styleError: changed.has("style") ? null : session.styleError,
    failure: null,
  };
}

/** Put another start under what a found value replaced, when that was the start. */
function movedFill(fill: Fill, from: string, to: string): Fill {
  const { before } = fill;
  return {
    ...fill,
    before: before.fill
      ? { ...before, fill: movedFill(before.fill, from, to) }
      : { ...before, text: before.text === from ? to : before.text },
  };
}

/** Go on from another start, which became known since the form opened. It never
 * replaces what the user filled in. */
export function withStart(session: Session, start: FormStart): Session {
  const from = draftOf(session.start);
  const to = draftOf(start);
  const { fills } = session;
  const draft = { ...session.draft };
  const fields = { ...fills.fields };
  for (const field of [
    "title",
    "artist",
    "year",
    "style",
    "description",
  ] as const) {
    const fill = fields[field];
    if (fill) {
      fields[field] = movedFill(fill, from[field], to[field]);
    } else if (draft[field] === from[field]) {
      draft[field] = to[field];
    }
  }
  if (draft.kind === from.kind) {
    draft.kind = to.kind;
  }
  for (const field of ["tags", "collections"] as const) {
    const before = new Set(from[field].map(nameKey));
    const left = new Set(draft[field].map(nameKey));
    const kept = to[field].filter((name) => {
      const key = nameKey(name);
      return left.has(key) || !before.has(key);
    });
    const there = new Set(kept.map(nameKey));
    const added = draft[field].filter((name) => {
      const key = nameKey(name);
      return !before.has(key) && !there.has(key);
    });
    draft[field] = [...kept, ...added];
  }
  return { ...session, start, draft, fills: { ...fills, fields } };
}

/** The names that a user may choose from. */
export function knownNames({ options }: LoadedOptions): KnownNames {
  // One name can stand for two entries, and artists can differ only in capitals. Each
  // is suggested once.
  const listOf = (
    entries: EntryChoice[] = [],
    otherNames: Record<string, string> = {},
  ): KnownList => {
    const names = new Map<string, string>();
    const alsoCalled = new Map<string, AlsoCalled>();
    for (const { name, also_called } of entries) {
      const shown = names.get(nameKey(name)) ?? name;
      names.set(nameKey(name), shown);
      alsoCalled.set(shown, { ...also_called, ...alsoCalled.get(shown) });
    }
    return {
      names: [...names.values()],
      alsoCalled,
      meant: new Map(
        Object.entries(otherNames).map(([name, shown]) => [
          nameKey(name),
          shown,
        ]),
      ),
    };
  };
  const artists = (options?.artists ?? []).flatMap(({ name, ...artist }) =>
    name === null ? [] : { ...artist, name },
  );
  const other = options?.other_names;
  return {
    artists: listOf(inOrder(artists, "count")),
    styles: listOf(options?.style_choices, other?.styles),
    tags: listOf(options?.tag_choices, other?.tags),
    collections: listOf(options?.collection_choices, other?.collections),
  };
}
