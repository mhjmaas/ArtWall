/** One time that the form with details is open. */

import type { Problems, SingleField } from "@/lib/completeArtwork";
import type { Language } from "@/lib/language/language";
import type { AlsoCalled } from "@/lib/nameMatches";
import { inOrder } from "@/lib/sortOrder";
import type { KnownNames } from "./editRules";
import { draftOf, type Draft, type FormStart } from "./formStart";
import { NO_FILLS, type Fill, type FormValues } from "./foundValues";
import { nameKey } from "@/lib/searchText";
import type { LoadedOptions } from "@/hooks/useFilterOptions";
import type { EntryChoice, OptionalEntryOption } from "@/lib/filterOptions";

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

/** The names that a user may choose from, by how often they are used. */
export function knownNames({ options }: LoadedOptions): KnownNames {
  const named = (artists: OptionalEntryOption[] = []) =>
    artists.flatMap(({ name, ...artist }) =>
      name === null ? [] : { ...artist, name },
    );
  const artists = named(options?.artists);
  const mostUsed = () => {
    const byKey = new Map<string, string>();
    for (const { name } of inOrder(artists, "count")) {
      const key = nameKey(name);
      byKey.set(key, byKey.get(key) ?? name);
    }
    return [...byKey.values()];
  };
  const byKey = (other: Record<string, string> = {}) =>
    new Map(
      Object.entries(other).map(([name, shown]) => [nameKey(name), shown]),
    );
  // Two entries can show one name, which is suggested once.
  const namesOf = (choices: EntryChoice[] = []) => [
    ...new Set(choices.map(({ name }) => name)),
  ];
  const alsoCalled = (entries: EntryChoice[] = []) => {
    const found = new Map<string, AlsoCalled>();
    for (const { name, also_called } of entries) {
      found.set(name, { ...also_called, ...found.get(name) });
    }
    return found;
  };
  const other = options?.other_names;
  return {
    artists: mostUsed(),
    styles: namesOf(options?.style_choices),
    tags: namesOf(options?.tag_choices),
    collections: namesOf(options?.collection_choices),
    otherNames: {
      styles: byKey(other?.styles),
      tags: byKey(other?.tags),
      collections: byKey(other?.collections),
    },
    alsoCalled: {
      artists: alsoCalled(artists),
      styles: alsoCalled(options?.style_choices),
      tags: alsoCalled(options?.tag_choices),
      collections: alsoCalled(options?.collection_choices),
    },
  };
}
