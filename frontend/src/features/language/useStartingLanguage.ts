import { useEffect, useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import { requestLanguage, startInLanguage, type ServedLanguage } from "./api";
import { homeAssistantLanguage } from "./homeAssistantLanguage";
import { messages } from "./messages";
import { languageToStartIn } from "./starting";

/** An answer takes milliseconds. After this, the page shows without one. */
const ANSWER_MS = 3000;

interface StartingLanguage {
  /** The page can show: a language is chosen, or it is known why not. */
  isKnown: boolean;
  /** Artwall is in the language of Home Assistant, because that was in it. */
  followsHomeAssistant: boolean;
  /** Why no language is chosen yet, in words. */
  problem: string | null;
  /** The user chose one, so why none could be found does not matter any more. */
  onChosen: () => void;
}

/** What came of finding a language. The error is gone once the user chose one. */
type Start = { served: ServedLanguage } | { error: Error | null };

/** Have a language chosen already when the first-time setup asks for it. Only a new
 * Artwall looks at Home Assistant and the browser for that, once. */
export function useStartingLanguage(
  /** The setup asks for it now. */
  asking: boolean,
  /** The server keeps that it does. Only then is one chosen, or the next visit would
   * find a language that nobody was asked about, and leave the step out. */
  isKept: boolean,
): StartingLanguage {
  const { language, told } = useLanguage();
  const { notChosen, noAnswer } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [start, setStart] = useState<Start | null>(null);
  const [isLate, setIsLate] = useState(false);
  const isWaiting = asking && start === null;
  const served = start !== null && "served" in start ? start.served : null;
  const canFind = asking && isKept && served === null;

  useEffect(() => {
    if (!canFind) {
      return;
    }
    const controller = new AbortController();
    const find = async () => {
      const now = await requestLanguage(controller.signal);
      return now.is_chosen
        ? now
        : startInLanguage(
            languageToStartIn(homeAssistantLanguage(), navigator.languages),
          );
    };
    find().then(
      (found) => {
        // Also when the user went on meanwhile: Artwall is in it now.
        told(found.chosen);
        setStart({ served: found });
      },
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          // Unless the user chose one meanwhile.
          setStart((latest) => latest ?? { error: asError(reason) });
        }
      },
    );
    return () => controller.abort();
  }, [canFind]);

  useEffect(() => {
    if (!isWaiting) {
      return;
    }
    const timer = window.setTimeout(() => setIsLate(true), ANSWER_MS);
    return () => {
      window.clearTimeout(timer);
      setIsLate(false);
    };
  }, [isWaiting]);

  const error = start !== null && "error" in start ? start.error : null;
  return {
    isKnown: start !== null || isLate,
    followsHomeAssistant: served?.because_of_home_assistant === language,
    problem: error
      ? notChosen(reasonOf(error, shared))
      : isWaiting && isLate
        ? noAnswer
        : null,
    onChosen: () =>
      setStart((latest) =>
        latest !== null && "served" in latest ? latest : { error: null },
      ),
  };
}
