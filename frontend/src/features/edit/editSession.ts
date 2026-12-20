/** One time that the form with an artwork's details is open. */

import { errorMessage, RequestError } from "@/lib/api";
import type { CompleteArtwork, Problems } from "@/lib/completeArtwork";
import { inOrder } from "@/lib/sortOrder";
import { draftOf, type Draft, type KnownNames } from "./editRules";
import { NO_FILLS, type FormValues } from "./foundValues";
import { nameKey } from "@/lib/searchText";
import type { LoadedOptions } from "@/hooks/useFilterOptions";
import { UNKNOWN_ARTIST } from "@/lib/wallState";

export const GONE =
  "This artwork is no longer in your art folder, so its details cannot be saved.";

export interface Session extends FormValues {
  /** The artwork as it was when the form opened. */
  original: CompleteArtwork;
  /** Problems show once the user has tried to save. */
  tried: boolean;
  /** What the server did not accept, until the field changes. */
  refused: Problems;
  saving: boolean;
  error: string | null;
}

export function newSession(original: CompleteArtwork): Session {
  return {
    original,
    draft: draftOf(original),
    fills: NO_FILLS,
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
    styles: options?.styles.map(({ name }) => name) ?? [],
    tags: names(options?.tags),
    collections: names(
      options?.collections.filter(({ source }) => source === "sidecar"),
    ),
  };
}

export function saveProblem(error: unknown, refused: Problems): string | null {
  if (Object.keys(refused).length > 0) {
    return null;
  }
  if (error instanceof RequestError && error.status === 404) {
    return GONE;
  }
  const reason =
    error instanceof RequestError ? error.reason : errorMessage(error);
  return `The details could not be saved. Try again. ${reason ?? errorMessage(error)}`;
}
