import { useEffect, useState } from "react";
import { errorMessage } from "@/lib/requestErrors";
import { requestFilterOptions, type FilterOptions } from "@/lib/filterOptions";

export interface LoadedOptions {
  /** Null until they are loaded for the first time. */
  options: FilterOptions | null;
  error: string | null;
  reload: () => void;
}

/**
 * Load the filter options when they are first needed, and again for every other
 * catalog snapshot. The ones before stay in place until the new ones arrive.
 */
export function useFilterOptions(
  needed: boolean,
  snapshot: number | null,
): LoadedOptions {
  const [options, setOptions] = useState<FilterOptions | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloads, setReloads] = useState(0);

  useEffect(() => {
    if (!needed) {
      return;
    }
    const request = new AbortController();
    requestFilterOptions({ signal: request.signal }).then(
      (loaded) => {
        setOptions(loaded);
        setError(null);
      },
      (reason: unknown) => {
        if (!request.signal.aborted) {
          setError(`The filters could not be loaded. ${errorMessage(reason)}`);
        }
      },
    );
    return () => request.abort();
  }, [needed, snapshot, reloads]);

  return { options, error, reload: () => setReloads((count) => count + 1) };
}
