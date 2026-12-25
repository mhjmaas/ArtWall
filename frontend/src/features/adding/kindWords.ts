import type { Kind, KindTold } from "@/lib/completeArtwork";
import type { NewWork } from "./useNewWork";

/** What there is to say about the kind, and nothing when the folder says it all. */
export function kindWords(
  { folder, asksKind, missing, problem }: NewWork,
  ownKind: Kind | null,
  /** The Curator has a model. */
  hasCurator: boolean,
): KindTold {
  const about = (words: string | null, wrong = false): KindTold => ({
    words,
    wrong,
    needed: asksKind,
  });
  if (missing === "kind") {
    return about(
      "Choose what this picture is. Nobody marked its folder yet.",
      true,
    );
  }
  if (problem?.about === "kind") {
    return about(problem.message, true);
  }
  if (asksKind) {
    return about("Nobody marked this folder yet, so say what this picture is.");
  }
  if (folder && folder.kind === null) {
    return about(
      "This is for this picture alone. The folder stays without a mark.",
    );
  }
  const kind = ownKind ?? folder?.kind;
  return about(
    hasCurator && kind && kind !== "art"
      ? "It is not art, so the Curator leaves it alone."
      : null,
  );
}
