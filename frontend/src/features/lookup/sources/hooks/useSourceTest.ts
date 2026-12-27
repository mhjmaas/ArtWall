import { useEffect, useRef, useState } from "react";
import { fieldProblems, reasonOf } from "@/lib/requestErrors";
import { testSource } from "@/features/lookup/sources/api";
import type { SourceForm } from "./useSourceForm";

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
  const [words, setWords] = useState("the bedroom van gogh");
  const [wordsProblem, setWordsProblem] = useState<string>();
  const [running, setRunning] = useState(false);
  const [report, setReport] = useState<string | null>(null);
  const requestRef = useRef<AbortController | null>(null);
  const sourceId = source?.id ?? null;

  useEffect(
    () => () => {
      // It is about what was in the form before.
      requestRef.current?.abort();
      setRunning(false);
      setReport(null);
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
    setReport(null);
    try {
      const answer = await testSource(source, draft, words, request.signal);
      if (!request.signal.aborted) {
        setReport(answer);
      }
    } catch (error: unknown) {
      if (request.signal.aborted) {
        return;
      }
      const refused = fieldProblems(error);
      const wrong = Object.keys(refused).length > 0;
      if (wrong) {
        refuse(refused);
        setWordsProblem(refused.words);
      }
      setReport(
        wrong
          ? "Not tried yet. Something in the form is not right."
          : `The test could not run. ${reasonOf(error)}`,
      );
    } finally {
      if (!request.signal.aborted) {
        setRunning(false);
      }
    }
  };

  return { words, setWords, wordsProblem, running, report, run: () => void run() };
}
