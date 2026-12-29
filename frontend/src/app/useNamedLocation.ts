import { useLayoutEffect } from "react";
import {
  currentLocation,
  type AppLocation,
} from "@/lib/navigation/routing";
import { filterSearch } from "@/lib/navigation/filterParameters";
import { replaceAddress } from "@/lib/navigation/historyEntry";
import type { FilterState } from "@/lib/wallState";

/**
 * Read the browser's address with its filters as they are called now, and keep it so,
 * whatever page is open. Another entry of the history can still have the names from
 * before a switch to another language.
 */
export function useNamedLocation(
  filters: FilterState,
  /** What filters are called now. */
  namedNow: (filters: FilterState) => FilterState,
): () => AppLocation {
  const readNamed = () => {
    const location = currentLocation();
    const named = namedNow(location.filters);
    if (named !== location.filters) {
      replaceAddress(`${window.location.pathname}${filterSearch(named)}`);
    }
    return { ...location, filters: named };
  };
  useLayoutEffect(() => {
    readNamed();
  }, [filters]);
  return readNamed;
}
