/** Saving what a user changed about an artwork. */

import {
  requestArtwork,
  type CompleteArtwork,
  type DetailChanges,
} from "@/lib/completeArtwork";
import { requestResponse } from "@/lib/api";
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
