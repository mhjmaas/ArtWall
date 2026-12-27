/** Saving what a user changed about an artwork, and what the form suggests. */

import {
  requestArtwork,
  type CompleteArtwork,
  type DetailChanges,
} from "@/lib/completeArtwork";
import { requestResponse, requestValidated } from "@/lib/api";
import { isRecord, isStringArray } from "@/lib/guards";
import type { FoundReferences } from "./foundValues";
import { toAddress } from "@/lib/navigation/addressText";

export function saveDetails(
  artworkId: string,
  changes: DetailChanges,
  found: FoundReferences,
  signal: AbortSignal,
): Promise<CompleteArtwork> {
  return requestArtwork(`/api/art/${toAddress(artworkId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...changes, found }),
    signal,
  });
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
