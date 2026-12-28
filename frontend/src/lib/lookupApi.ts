/** Looking up an artwork in the metadata sources, through the Artwall server. */

import { isTextByName, requestValidated } from "./api";
import {
  isNullableNumber,
  isNullableString,
  isRecord,
  isStringArray,
} from "./guards";
import type { TextsByLanguage } from "./textsByLanguage";

/** What a source tells about an artwork that may be the right one. */
interface SourceResult {
  /** Artwall knows the result by this for a while, also when details are saved. */
  reference: string;
  /** Its texts in the languages of Artwall, or in the only one that there is. */
  titles: TextsByLanguage;
  artist_names: TextsByLanguage;
  descriptions: TextsByLanguage;
  year: number | null;
  style: string | null;
  tags: string[];
  /** A small picture to recognize it by. */
  picture_url: string | null;
  /** The source only shows the picture on its own page. */
  picture_not_shared: boolean;
  /** The source's own page about it. */
  link: string | null;
  /** Its style, description, tags, and link are still to be asked for. */
  has_more: boolean;
}

export interface FoundResult extends SourceResult {
  /** The name of the source. */
  source: string;
}

function isResult(value: unknown): value is SourceResult {
  return (
    isRecord(value) &&
    typeof value.reference === "string" &&
    isTextByName(value.titles) &&
    isTextByName(value.artist_names) &&
    isTextByName(value.descriptions) &&
    isNullableNumber(value.year) &&
    isNullableString(value.style) &&
    isStringArray(value.tags) &&
    isNullableString(value.picture_url) &&
    typeof value.picture_not_shared === "boolean" &&
    typeof value.has_more === "boolean" &&
    (value.link === null ||
      (typeof value.link === "string" && /^https?:\/\//.test(value.link)))
  );
}

function isAnswer(value: unknown): value is { results: SourceResult[] } {
  return (
    isRecord(value) &&
    Array.isArray(value.results) &&
    value.results.every(isResult)
  );
}

/**
 * Search one source, so that a slow one does not hold up the others. What it
 * answered before is used again, unless the search is fresh.
 */
export async function searchSource(
  source: { id: string; name: string },
  words: string,
  fresh: boolean,
  signal: AbortSignal,
): Promise<FoundResult[]> {
  const { results } = await requestValidated(
    `/api/sources/${encodeURIComponent(source.id)}/search`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ words, fresh }),
      signal,
    },
    isAnswer,
  );
  return results.map((result) => ({ ...result, source: source.name }));
}

/** Return a result with the details that its search left out, under the same
 * reference. */
export async function completeResult(
  result: FoundResult,
  signal: AbortSignal,
): Promise<FoundResult> {
  const complete = await requestValidated(
    `/api/lookup/results/${encodeURIComponent(result.reference)}/details`,
    { method: "POST", signal },
    isResult,
  );
  return { ...complete, source: result.source };
}

/** The results of one source that the Curator considered. */
export interface ConsideredSource {
  id: string;
  name: string;
  results: FoundResult[];
}

function isConsidered(
  value: unknown,
): value is { sources: { id: string; name: string; results: SourceResult[] }[] } {
  return (
    isRecord(value) &&
    Array.isArray(value.sources) &&
    value.sources.every(
      (source) =>
        isRecord(source) &&
        typeof source.id === "string" &&
        typeof source.name === "string" &&
        isAnswer(source),
    )
  );
}

/**
 * Return the results that the Curator considered for an artwork, by source, to
 * choose from as from a search.
 */
export async function requestConsidered(
  artworkId: string,
  signal: AbortSignal,
): Promise<ConsideredSource[]> {
  const { sources } = await requestValidated(
    "/api/lookup/considered",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: artworkId }),
      signal,
    },
    isConsidered,
  );
  return sources.map(({ id, name, results }) => ({
    id,
    name,
    results: results.map((result) => ({ ...result, source: name })),
  }));
}
