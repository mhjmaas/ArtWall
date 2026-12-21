/** Looking up an artwork in the metadata sources, through the Artwall server. */

import {
  isNullableNumber,
  isNullableString,
  isRecord,
  isStringArray,
  requestValidated,
} from "./api";

/** What a source tells about an artwork that may be the right one. */
interface SourceResult {
  /** Artwall knows the result by this for a while, also when details are saved. */
  reference: string;
  title: string | null;
  artist: string | null;
  year: number | null;
  style: string | null;
  description: string | null;
  tags: string[];
  /** A small picture to recognize it by. */
  picture_url: string | null;
  /** The source's own page about it. */
  link: string | null;
}

export interface FoundResult extends SourceResult {
  /** The name of the source. */
  source: string;
}

function isResult(value: unknown): value is SourceResult {
  return (
    isRecord(value) &&
    typeof value.reference === "string" &&
    isNullableString(value.title) &&
    isNullableString(value.artist) &&
    isNullableNumber(value.year) &&
    isNullableString(value.style) &&
    isNullableString(value.description) &&
    isStringArray(value.tags) &&
    isNullableString(value.picture_url) &&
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
