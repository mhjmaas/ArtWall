import { useEffect, useState } from "react";
import { requestTitles, type TitleMatch } from "@/features/filters/api";
import { asError } from "@/lib/requestErrors";
import { filterParameters } from "@/lib/navigation/filterParameters";
import type { FilterState } from "@/lib/wallState";

export interface TitleMatches {
  items: TitleMatch[];
  total: number;
  error: Error | null;
  /** The words that nothing in the art has, or null while that is not known. */
  misspelled: string[] | null;
  /** The titles that the words ask for are not here yet. */
  loading: boolean;
  reload: () => void;
}

interface Answer extends Omit<TitleMatches, "loading" | "reload"> {
  parameters: string | null;
}

const NONE: Answer = {
  parameters: null,
  items: [],
  total: 0,
  error: null,
  misspelled: null,
};

/** What asks for the first artworks with the words in a title. */
function titleParameters(filters: FilterState, limit: number): string {
  const parameters = filterParameters({ ...filters, query: "" });
  parameters.set("title", filters.query);
  parameters.set("limit", String(limit));
  return parameters.toString();
}

/**
 * Find artworks by title, among those that match the filters. The titles before
 * stay until the new ones arrive, and an answer to older words is never shown.
 */
export function useTitleMatches(
  filters: FilterState,
  limit: number,
  snapshot: number | null,
): TitleMatches {
  const parameters = filters.query.trim()
    ? titleParameters(filters, limit)
    : null;
  const [answer, setAnswer] = useState(NONE);
  const [reloads, setReloads] = useState(0);

  useEffect(() => {
    if (parameters === null) {
      // So that the next words do not start with the titles for these.
      setAnswer(NONE);
      return;
    }
    const request = new AbortController();
    requestTitles(parameters, request.signal).then(
      (found) => {
        if (!request.signal.aborted) {
          setAnswer({ parameters, ...found, error: null });
        }
      },
      (reason: unknown) => {
        if (!request.signal.aborted) {
          setAnswer({ ...NONE, parameters, error: asError(reason) });
        }
      },
    );
    return () => request.abort();
  }, [parameters, snapshot, reloads]);

  const { items, total, error, misspelled } =
    parameters === null ? NONE : answer;
  const loading = parameters !== null && answer.parameters !== parameters;
  return {
    items,
    total,
    error,
    misspelled: loading ? null : misspelled,
    loading,
    reload: () => setReloads((count) => count + 1),
  };
}
