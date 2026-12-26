import { requestResponse } from "@/lib/api";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { toAddress } from "@/lib/navigation/addressText";

/** Permanently delete a confirmed artwork and all of its places. */
export async function requestDeleteArtwork(
  artwork: CompleteArtwork,
): Promise<void> {
  await requestResponse(`/api/art/${toAddress(artwork.id)}`, {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sha256: artwork.sha256,
      places: artwork.places.map(({ relative_path }) => relative_path),
    }),
  });
}
