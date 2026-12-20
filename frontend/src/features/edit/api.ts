/** Saving what a user changed about an artwork. */

import {
  requestArtwork,
  type CompleteArtwork,
  type DetailChanges,
} from "@/lib/completeArtwork";
import type { FoundReferences } from "./foundValues";

export function saveDetails(
  artworkId: string,
  changes: DetailChanges,
  found: FoundReferences,
  signal: AbortSignal,
): Promise<CompleteArtwork> {
  return requestArtwork(`/api/art/${encodeURIComponent(artworkId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...changes, found }),
    signal,
  });
}
