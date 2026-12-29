import { useEffect, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { followEvents } from "@/lib/followEvents";
import type { Language } from "@/lib/language/language";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import {
  isAnyWaiting,
  isTranslations,
  orderTranslations,
  stopTranslations,
  TRANSLATIONS_EVENTS,
  type Translations,
} from "./api";
import { messages } from "./messages";

/** What did not work, by its message. */
type Failed = "notStarted" | "notTranslated" | "notStopped";

interface TranslationsState {
  /** Null until it has been told. */
  status: Translations | null;
  /** Why the last request failed, in words. */
  problem: string | null;
  /** A request is on its way. */
  asking: boolean;
  /** Order what is lacking, or with again also what the Curator translated before. Tells
   * whether it runs now. */
  order: (language: Language, again?: boolean) => Promise<boolean>;
  /** Tells whether it still runs. */
  stop: () => Promise<boolean>;
}

/** Follow what the works lack and how far the orders are, and order or stop that. */
export function useTranslations(): TranslationsState {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [status, setStatus] = useState<Translations | null>(null);
  const [asking, setAsking] = useState(false);
  const [problem, setProblem] = useState<{
    failed: Failed;
    reason: Error;
  } | null>(null);

  useEffect(
    () =>
      followEvents(TRANSLATIONS_EVENTS, (told) => {
        if (isTranslations(told)) {
          setStatus(told);
        }
      }),
    [],
  );

  /** Return whether anything runs after a request, or as before when it failed. */
  const ask = async (
    request: () => Promise<Translations>,
    failed: Failed,
  ): Promise<boolean> => {
    setAsking(true);
    setProblem(null);
    try {
      // The events tell the same, and may already tell what came after this answer.
      return isAnyWaiting(await request());
    } catch (reason: unknown) {
      setProblem({ failed, reason: asError(reason) });
      return failed === "notStopped";
    } finally {
      setAsking(false);
    }
  };

  return {
    status,
    problem: problem && words[problem.failed](reasonOf(problem.reason, shared)),
    asking,
    order: (language, again = false) =>
      ask(
        () => orderTranslations(language, again),
        status?.has_model ? "notTranslated" : "notStarted",
      ),
    stop: () => ask(stopTranslations, "notStopped"),
  };
}
