/** Requests of the filter drawer. */

import { isArtwork, requestValidated, type Artwork } from "@/lib/api";
import { isFiniteNumber, isRecord } from "@/lib/guards";
import type { NameMatch } from "@/lib/nameMatches";

/** An artwork that was found by a title. */
export interface TitleMatch extends NameMatch {
  artwork: Artwork;
}

/** The title that has the words, when the one that shows lacks some. */
interface MatchedTitle {
  title: string;
  language: string;
}

interface TitleList {
  items: (Artwork & { matched_title: MatchedTitle | null })[];
  total: number;
  misspelled: string[];
}

const isMatchedTitle = (value: unknown): value is MatchedTitle =>
  isRecord(value) &&
  typeof value.title === "string" &&
  typeof value.language === "string";

const isTitleList = (value: unknown): value is TitleList =>
  isRecord(value) &&
  Array.isArray(value.items) &&
  value.items.every(
    (item: unknown) =>
      isRecord(item) &&
      isArtwork(item) &&
      (item.matched_title === null || isMatchedTitle(item.matched_title)),
  ) &&
  isFiniteNumber(value.total) &&
  Array.isArray(value.misspelled) &&
  value.misspelled.every((word) => typeof word === "string");

/** Find the first artworks with the words in a title, how many there are, and which of
 * the words nothing in the art has. */
export async function requestTitles(
  parameters: string,
  signal: AbortSignal,
): Promise<{ items: TitleMatch[]; total: number; misspelled: string[] }> {
  const { items, total, misspelled } = await requestValidated(
    `/api/art/titles?${parameters}`,
    { signal },
    isTitleList,
  );
  return {
    items: items.map(({ matched_title: matched, ...artwork }) => ({
      artwork,
      otherName: matched
        ? { name: matched.title, language: matched.language }
        : undefined,
    })),
    total,
    misspelled,
  };
}
