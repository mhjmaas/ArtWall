/** The wall with everything that has the artist, style, tag, or collection of a work. */

import type { Artwork } from "@/lib/api";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { filterValue } from "@/lib/nameFilters";
import { collectionsIn } from "@/lib/navigation/filterParameters";
import type { FilterState } from "@/lib/wallState";

type Filtered = "artist" | "style" | "tag" | "collection";

/** What filters by something of a work, by its name on the label. */
export function filterBy(
  artwork: Artwork | CompleteArtwork,
  what: Filtered,
  name: string,
): Partial<FilterState> {
  // Another one can have the same name, which the work tells once it is complete.
  const told =
    "filter_values" in artwork ? artwork.filter_values[what]?.[name] : undefined;
  switch (what) {
    case "artist":
      return { selectedArtists: [told ?? filterValue("artist", name)] };
    case "style":
      return { selectedStyles: [told ?? filterValue("style", name)] };
    case "tag":
      return { selectedTags: [told ?? name] };
    case "collection":
      // An artwork's own collections are always its sidecar's.
      return { selectedCollections: collectionsIn([told ?? `sidecar:${name}`]) };
  }
}
