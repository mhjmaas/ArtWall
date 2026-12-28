/** Saving what a user changed about an artwork, and what the form suggests. */

import {
  isCompleteArtwork,
  type CompleteArtwork,
  type DetailChanges,
} from "@/lib/completeArtwork";
import { requestResponse, requestValidated } from "@/lib/api";
import { isRecord, isStringArray } from "@/lib/guards";
import type { Language } from "@/lib/language/language";
import type { FoundReferences } from "@/features/edit/found/foundValues";
import { toAddress } from "@/lib/navigation/addressText";

/** An artwork as it was saved, and what else saving it changed. */
export interface SavedDetails {
  artwork: CompleteArtwork;
  /** The names of the artists who turned out to be one, or none. */
  oneArtistNow: string[];
}

function isSavedArtwork(
  value: unknown,
): value is CompleteArtwork & { one_artist_now?: string[] } {
  return (
    isRecord(value) &&
    (value.one_artist_now === undefined ||
      isStringArray(value.one_artist_now)) &&
    isCompleteArtwork(value)
  );
}

export async function saveDetails(
  artworkId: string,
  changes: DetailChanges,
  found: FoundReferences,
  language: Language,
  signal: AbortSignal,
): Promise<SavedDetails> {
  const { one_artist_now: oneArtistNow = [], ...artwork } =
    await requestValidated(
      `/api/art/${toAddress(artworkId)}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...changes, found, language }),
        signal,
      },
      isSavedArtwork,
    );
  return { artwork, oneArtistNow };
}

/** Add a style to the list of styles, which the server spells as it keeps it. */
export async function addStyle(name: string): Promise<void> {
  await requestResponse("/api/lists/styles", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
}

function isAlikeArtists(value: unknown): value is { artists: string[] } {
  return isRecord(value) && isStringArray(value.artists);
}

/** Find the artists whose names are like what is typed, but without its words. */
export async function requestAlikeArtists(
  typed: string,
  signal: AbortSignal,
): Promise<string[]> {
  const query = new URLSearchParams({ q: typed });
  const { artists } = await requestValidated(
    `/api/artists/like?${query.toString()}`,
    { signal },
    isAlikeArtists,
  );
  return artists;
}
