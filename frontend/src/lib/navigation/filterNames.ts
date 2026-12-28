/** Following the names in filters. A style, tag, collection, or artist is called something
 * else in another language, and an address from before a switch still has the old name. */

import type { SectionList } from "@/lib/api";
import type { FilterState } from "@/lib/wallState";
import {
  filterParameters,
  filterSearch,
  filtersFromParameters,
} from "./filterParameters";

export interface FilterNames {
  /** Return filters with the names that the server says they have now: the very same
   * filters when nothing in them is called something else. */
  follow: (
    filters: FilterState,
    renamed: SectionList["renamed"],
  ) => FilterState;
  /** The same for filters from an address, as far as they were on the wall before. */
  now: (filters: FilterState) => FilterState;
}

export function createFilterNames(): FilterNames {
  /** Filters under their next names, by how an address wrote them. Whatever something is
   * renamed to has no next name any more, so following these always ends. */
  const next = new Map<string, FilterState>();
  return {
    follow: (filters, renamed) => {
      const values = [...filterParameters(filters)];
      const latest = values.map(([parameter, value]) => {
        const names = new Map(Object.entries(renamed[parameter] ?? {}));
        return [parameter, names.get(value) ?? value];
      });
      if (latest.every(([, value], index) => value === values[index][1])) {
        return filters;
      }
      const found = filtersFromParameters(new URLSearchParams(latest));
      next.delete(filterSearch(found));
      next.set(filterSearch(filters), found);
      return found;
    },
    now: (filters) => {
      let latest = filters;
      for (;;) {
        const found = next.get(filterSearch(latest));
        if (!found) {
          return latest;
        }
        latest = found;
      }
    },
  };
}
