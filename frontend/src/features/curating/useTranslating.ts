import { useRef, useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import { askForTranslation, requestWork } from "./api";
import { messages } from "./messages";

export interface Translating {
  /** It was asked for just now, which the artwork does not tell yet. */
  asking: boolean;
  /** Why it could not be asked for. */
  problem: string | null;
  start: () => void;
}

/**
 * Have the Curator translate one artwork into the language of Artwall. Whether it waits
 * for that, and what came of it, is told with the artwork, so that every open page
 * follows it, also after a reload.
 */
export function useTranslating(
  artworkId: string,
  onAsked: (artwork: CompleteArtwork) => void,
): Translating {
  const { served } = useLanguage();
  const { notes } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [asking, setAsking] = useState<string | null>(null);
  const [problem, setProblem] = useState<{ id: string; reason: Error } | null>(
    null,
  );
  const onAskedRef = useRef(onAsked);
  onAskedRef.current = onAsked;

  const start = async () => {
    setProblem(null);
    setAsking(artworkId);
    try {
      await askForTranslation(artworkId, served);
      onAskedRef.current(await requestWork(artworkId));
    } catch (reason: unknown) {
      setProblem({ id: artworkId, reason: asError(reason) });
    } finally {
      setAsking((now) => (now === artworkId ? null : now));
    }
  };

  return {
    asking: asking === artworkId,
    problem:
      problem?.id === artworkId
        ? notes.notAskedFor(reasonOf(problem.reason, shared))
        : null,
    start: () => void start(),
  };
}
