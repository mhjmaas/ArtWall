import type { Kind, KindTold } from "@/lib/completeArtwork";
import { codeWords } from "@/lib/language/codes/list";
import type { SharedMessages } from "@/lib/language/messages";
import type { AddingWords } from "./language/messages";
import type { NewWork } from "./useNewWork";

/** What there is to say about the kind, and nothing when the folder says it all. */
export function kindWords(
  {
    folder,
    asksHolds,
    heldKind,
    returning,
    earlierKind,
    asksKind,
    missing,
    problem,
  }: NewWork,
  ownKind: Kind | null,
  /** The Curator has a model. */
  hasCurator: boolean,
  { kind: say }: AddingWords,
  { codes }: SharedMessages,
): KindTold {
  const about = (words: string | null, wrong = false): KindTold => ({
    words,
    wrong,
  });
  const aboutKind = (kind: Kind | null) =>
    about(hasCurator && kind && kind !== "art" ? say.leftAlone : null);
  if (earlierKind && !ownKind) {
    const kind = earlierKind === "ai-image" ? "ai-image" : "other";
    return about(say.earlier(kind, hasCurator));
  }
  if (asksHolds && !(returning && ownKind)) {
    // The question under the folder says the rest.
    return aboutKind(heldKind);
  }
  if (missing === "kind" || problem?.about === "kind") {
    return about(codeWords({ code: "kind-missing", values: {} }, codes), true);
  }
  if (asksKind) {
    return about(say.unmarked);
  }
  if (folder && folder.kind === null) {
    return about(say.ownOnly);
  }
  return aboutKind(ownKind ?? folder?.kind ?? null);
}
