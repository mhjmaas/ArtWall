import type { CollectionOption } from "@/lib/api";
import { isKind } from "@/lib/completeArtwork";
import { isStatusFilter } from "@/lib/curation";
import { isLanguage } from "@/lib/language/language";
import { filterKey, type NameField } from "@/lib/nameFilters";
import { periodsInAddress } from "@/lib/periods";
import { nameKey } from "@/lib/searchText";
import type { FilterState } from "@/lib/wallState";

// Artwall's own addresses and the API name every filter the same. A new filter
// needs one line in each of these functions.

/** Write the search and every active filter as URL parameters. */
export function filterParameters(filters: FilterState): URLSearchParams {
  const parameters = new URLSearchParams();
  if (filters.query) {
    parameters.set("q", filters.query);
  }
  if (filters.favoritesOnly) {
    parameters.set("favorite", "true");
  }
  for (const folder of filters.selectedFolders) {
    parameters.append("folder", folder);
  }
  for (const { source, name } of filters.selectedCollections) {
    parameters.append("collection", `${source}:${name}`);
  }
  for (const artist of filters.selectedArtists) {
    parameters.append("artist", artist);
  }
  for (const year of filters.selectedYears) {
    parameters.append("year", year);
  }
  for (const tag of filters.selectedTags) {
    parameters.append("tag", tag);
  }
  for (const style of filters.selectedStyles) {
    parameters.append("style", style);
  }
  for (const kind of filters.selectedKinds) {
    parameters.append("kind", kind);
  }
  for (const status of filters.selectedStatuses) {
    parameters.append("status", status);
  }
  if (filters.untranslated) {
    parameters.set("untranslated", filters.untranslated);
  }
  return parameters;
}

/** Read the filters back from an address, leaving out what makes no sense. */
export function filtersFromParameters(
  parameters: URLSearchParams,
): FilterState {
  const untranslated = parameters.get("untranslated");
  return {
    query: parameters.get("q") ?? "",
    favoritesOnly: parameters.get("favorite") === "true",
    selectedFolders: distinctValues(parameters, "folder"),
    selectedCollections: collectionsIn(
      distinctValues(parameters, "collection"),
    ),
    selectedArtists: distinctFilters(parameters, "artist"),
    selectedYears: [
      ...new Set(distinctValues(parameters, "year").flatMap(periodsInAddress)),
    ],
    selectedTags: distinct(parameters, "tag", nameKey),
    selectedStyles: distinctFilters(parameters, "style"),
    selectedKinds: distinctValues(parameters, "kind").filter(isKind),
    selectedStatuses: distinctValues(parameters, "status").filter(isStatusFilter),
    untranslated: isLanguage(untranslated) ? untranslated : null,
  };
}

/** The part of an address that carries the filters: "?q=boats", or nothing. */
export function filterSearch(filters: FilterState): string {
  const search = filterParameters(filters).toString();
  return search && `?${search}`;
}

function distinctValues(parameters: URLSearchParams, name: string): string[] {
  return [...new Set(parameters.getAll(name).filter(Boolean))];
}

/** Read names, leaving out empty ones and other spellings of the same one. */
function distinct(
  parameters: URLSearchParams,
  name: string,
  keyOf: (value: string) => string | null,
): string[] {
  const names = new Map<string | null, string>();
  for (const value of distinctValues(parameters, name)) {
    const key = keyOf(value);
    if (key !== "" && !names.has(key)) {
      names.set(key, value);
    }
  }
  return [...names.values()];
}

/** Read artists or styles. Works without one have the key null. */
function distinctFilters(
  parameters: URLSearchParams,
  field: NameField,
): string[] {
  return distinct(parameters, field, (value) => filterKey(field, value));
}

/** Read collections as addresses have them, such as "sidecar:Boats". */
export function collectionsIn(values: string[]): CollectionOption[] {
  return values.flatMap((value) => {
    // Only the first colon separates: a name may have its own.
    const [, source, name] =
      /^(sidecar|saved-search):(.+)$/s.exec(value) ?? [];
    return source && name ? [{ source, name }] : [];
  });
}
