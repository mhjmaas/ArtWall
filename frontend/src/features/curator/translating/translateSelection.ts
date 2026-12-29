/** Having the Curator only translate the works that a search and filters choose. */

import { requestValidated } from "@/lib/api";
import { isFiniteNumber, isRecord } from "@/lib/guards";
import { filterParameters } from "@/lib/navigation/filterParameters";
import type { FilterState } from "@/lib/wallState";

const addressOf = (filters: FilterState) => {
  const parameters = filterParameters(filters).toString();
  return `/api/translations/selection${parameters ? `?${parameters}` : ""}`;
};

/** The works of a selection that lack something in the language of Artwall. */
export interface Untranslated {
  language: string;
  works: number;
}

/** Count the works that the search and filters choose and that lack something. That is
 * none for who never switched the language. */
export function requestUntranslated(
  filters: FilterState,
  signal?: AbortSignal,
): Promise<Untranslated> {
  return requestValidated(
    addressOf(filters),
    { signal },
    (value: unknown): value is Untranslated =>
      isRecord(value) &&
      typeof value.language === "string" &&
      isFiniteNumber(value.works),
  );
}

/** Have the Curator translate the works that the search and filters choose now, as far
 * as they lack something. Return how many those are. */
export async function translateSelection(
  filters: FilterState,
  language: string,
): Promise<number> {
  const answer = await requestValidated(
    addressOf(filters),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language }),
    },
    (value: unknown): value is { works: number } =>
      isRecord(value) && isFiniteNumber(value.works),
  );
  return answer.works;
}
