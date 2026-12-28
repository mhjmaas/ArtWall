import type { Draft } from "@/features/edit/formStart";
import { wordFinder } from "@/lib/searchText";

/** The words to start a search with. File names often hold the artist already. */
export function searchWords({ title, artist }: Draft): string {
  const complete = wordFinder(artist)(title) ? title : `${title} ${artist}`;
  return complete.trim();
}
