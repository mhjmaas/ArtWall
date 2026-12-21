/** Keep the search and the filters under a name, as a collection of its own. */

import { requestResponse } from "@/lib/api";
import { toAddress } from "@/lib/navigation/addressText";
import { filterParameters } from "@/lib/navigation/filterParameters";
import type { FilterState } from "@/lib/wallState";

const ADDRESS = "/api/saved-searches";

const addressOf = (name: string) => `${ADDRESS}/${toAddress(name)}`;

/** Why some of the filters that are on cannot be saved, or null when all can. */
export function savingObstacle(filters: FilterState): string | null {
  if (filters.favoritesOnly) {
    return "Favorites cannot be part of a saved collection.";
  }
  if (filters.selectedCollections.some(({ source }) => source === "saved-search")) {
    return "A saved search cannot be part of another one.";
  }
  return null;
}

/** Save the filters under a new name, or in place of the search with that name. */
export async function saveSearch(
  name: string,
  filters: FilterState,
  replace: boolean,
): Promise<void> {
  const parameters = filterParameters(filters);
  await requestResponse(replace ? addressOf(name) : ADDRESS, {
    method: replace ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      query: filters.query.trim(),
      folders: parameters.getAll("folder"),
      collections: parameters.getAll("collection"),
      artists: parameters.getAll("artist"),
      years: parameters.getAll("year"),
      tags: parameters.getAll("tag"),
      styles: parameters.getAll("style"),
      kinds: parameters.getAll("kind"),
      statuses: parameters.getAll("status"),
    }),
  });
}

export async function deleteSearch(name: string): Promise<void> {
  await requestResponse(addressOf(name), { method: "DELETE" });
}
