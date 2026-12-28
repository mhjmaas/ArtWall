import { useEffect, useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { homeAssistantLanguage } from "@/lib/homeAssistantLanguage";
import {
  requestLanguage,
  startInLanguage,
  type ServedLanguage,
} from "@/lib/language/api";
import { languageToStartIn } from "@/lib/language/starting";
import { asError } from "@/lib/requestErrors";

interface StartingLanguage {
  /** A language is chosen, or it is known why that did not work. */
  isKnown: boolean;
  /** Artwall is in the language of Home Assistant, because that was in it. */
  followsHomeAssistant: boolean;
  /** Why no language could be chosen, until the user has chosen one. */
  problem: Error | null;
}

/** What this page found, or why it could not tell or keep that. */
type Start = { served: ServedLanguage } | { problem: Error; shown: string };

/** Have a language chosen already when the first-time setup asks for it. Only a new
 * Artwall looks at Home Assistant and the browser for that, once. */
export function useStartingLanguage(
  /** The setup asks for it now. */
  asking: boolean,
): StartingLanguage {
  const { language, told } = useLanguage();
  const [start, setStart] = useState<Start | null>(null);
  const isSettled = start !== null && "served" in start;

  useEffect(() => {
    if (!asking || isSettled) {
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
      (served) => {
        // Also when the user went on meanwhile: Artwall is in it now.
        told(served.chosen);
        setStart({ served });
      },
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setStart({ problem: asError(reason), shown: language });
        }
      },
    );
    return () => controller.abort();
  }, [asking, isSettled]);

  return {
    isKnown: start !== null,
    followsHomeAssistant:
      isSettled && start.served.because_of_home_assistant === language,
    problem:
      start !== null && "problem" in start && start.shown === language
        ? start.problem
        : null,
  };
}
