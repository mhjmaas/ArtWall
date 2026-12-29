import { useEffect, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf, refusedFields } from "@/lib/requestErrors";
import { inPlainWords, type Told } from "@/lib/told";
import { testSource } from "@/features/lookup/sources/api";
import { messages } from "@/features/lookup/sources/messages";
import type { SourceForm } from "./useSourceForm";

/** What came of it: what the source did, that the form is not right, or why the test
 * could not run. */
type Outcome = { told: Told } | "refused" | Error;

export interface SourceTest {
  words: string;
  setWords: (words: string) => void;
  /** What is wrong with the words. */
  wordsProblem: string | undefined;
  running: boolean;
  /** Null until it has run with what is in the form now. */
  report: string | null;
  run: () => void;
}

/** Try out what is in the form, saved or not. */
export function useSourceTest({
  source,
  draft,
  refuse,
}: SourceForm): SourceTest {
  const { test } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [words, setWords] = useState("the bedroom van gogh");
  const [wordsProblem, setWordsProblem] = useState<Told>();
  const [running, setRunning] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const requestRef = useRef<AbortController | null>(null);
  const sourceId = source?.id ?? null;

  useEffect(
    () => () => {
      // It is about what was in the form before.
      requestRef.current?.abort();
      setRunning(false);
      setOutcome(null);
      setWordsProblem(undefined);
    },
    [sourceId, draft, words],
  );

  const run = async () => {
    if (running) {
      return;
    }
    const request = new AbortController();
    requestRef.current = request;
    setRunning(true);
    setOutcome(null);
    try {
      const told = await testSource(source, draft, words, request.signal);
      if (!request.signal.aborted) {
        setOutcome({ told });
      }
    } catch (error: unknown) {
      if (request.signal.aborted) {
        return;
      }
      const refused = refusedFields(error);
      const wrong = Object.keys(refused).length > 0;
      if (wrong) {
        refuse(refused);
        setWordsProblem(refused.words);
      }
      setOutcome(wrong ? "refused" : asError(error));
    } finally {
      if (!request.signal.aborted) {
        setRunning(false);
      }
    }
  };

  const reportOf = (one: Outcome): string => {
    if (one === "refused") {
      return test.notTried;
    }
    return one instanceof Error
      ? test.failed(reasonOf(one, shared))
      : inPlainWords(one.told, shared);
  };

  return {
    words,
    setWords,
    wordsProblem: wordsProblem && inPlainWords(wordsProblem, shared),
    running,
    report: outcome && reportOf(outcome),
    run: () => void run(),
  };
}
