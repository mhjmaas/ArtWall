import { useEffect, useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import type { FilterState } from "@/lib/wallState";
import { messages } from "@/features/curator/language/queue/messages";
import {
  requestUntranslated,
  translateSelection,
  type Untranslated,
} from "./translateSelection";

interface OnlyTranslateProps {
  /** The search and filters that choose the works on the wall. */
  filters: FilterState;
  /** There is one work to curate. */
  isAlone: boolean;
  /** The works wait in the queue now. */
  onAdded: () => void;
}

/**
 * Offers to have the Curator only translate the works that are to be curated, when any of
 * them lacks something in the language of Artwall. It is not there otherwise.
 */
export default function OnlyTranslate({
  filters,
  isAlone,
  onAdded,
}: OnlyTranslateProps) {
  const words = useMessages(messages).again.translate;
  const shared = useMessages(sharedMessages);
  const { served } = useLanguage();
  const [lacking, setLacking] = useState<Untranslated | null>(null);
  const [problem, setProblem] = useState<Error | null>(null);
  const [isAsking, setAsking] = useState(false);
  // The wall changed since the works were counted.
  const [isOver, setOver] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    requestUntranslated(filters, controller.signal).then(setLacking, () => {
      // It is only an offer, and the choices below it are there.
    });
    return () => controller.abort();
  }, [filters, served]);

  if (!lacking?.works) {
    return null;
  }
  const { language, works } = lacking;
  const translate = () => {
    if (isAsking) {
      return;
    }
    setAsking(true);
    setProblem(null);
    translateSelection(filters, language)
      .then(
        (count) => (count > 0 ? onAdded() : setOver(true)),
        (reason: unknown) => setProblem(asError(reason)),
      )
      .finally(() => setAsking(false));
  };
  const told = isAlone
    ? words.lackingAlone(language)
    : words.lacking(works, language);
  return (
    <div className="curate-again-translate">
      <p role="status">
        <b>{isOver ? words.nothingLeft : told}</b>
      </p>
      {!isOver && (
        <button
          type="button"
          className="text-link"
          aria-busy={isAsking}
          aria-disabled={isAsking}
          onClick={translate}
        >
          {isAlone ? words.onlyIt : words.only}
        </button>
      )}
      {problem && (
        <p role="alert" className="edit-problem">
          {words.notOrdered(reasonOf(problem, shared))}
        </p>
      )}
    </div>
  );
}
