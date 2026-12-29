import { useEffect, useId, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf, refusedFields } from "@/lib/requestErrors";
import { inPlainWords, type Told } from "@/lib/told";
import { isStored, testWebSearch, type Engine, type WebSearch } from "./api";

import { messages } from "./messages";

/** What came of it: what the service did, that there is no key or address yet, or why
 * the test could not run. */
type Outcome = { told: Told } | "not-set-up" | Error;

interface WebSearchTesterProps {
  web: WebSearch;
  /** The service that is shown, which may not be in use yet. */
  engine: Engine;
  /** It counts as a search. */
  onTested: (web: WebSearch) => void;
}

/** Runs one real search of the web, and tells the first page. */
export default function WebSearchTester({
  web,
  engine,
  onTested,
}: WebSearchTesterProps) {
  const { test } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [words, setWords] = useState("die welle hagemeister");
  const [problem, setProblem] = useState<Told>();
  const [running, setRunning] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const requestRef = useRef<AbortController | null>(null);
  const reportRef = useRef<HTMLParagraphElement>(null);
  const headingId = useId();
  const problemId = useId();
  useEffect(() => () => requestRef.current?.abort(), []);
  useEffect(() => {
    if (outcome) {
      reportRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [outcome]);

  const isTavily = engine === "tavily";

  const run = async () => {
    if (running) {
      return;
    }
    if (!isStored(web, engine)) {
      setOutcome("not-set-up");
      return;
    }
    const request = new AbortController();
    requestRef.current = request;
    setRunning(true);
    setOutcome(null);
    try {
      const { message, web_search } = await testWebSearch(words, request.signal);
      if (!request.signal.aborted) {
        onTested(web_search);
        setOutcome({ told: message });
      }
    } catch (error: unknown) {
      if (!request.signal.aborted) {
        const refused = refusedFields(error).words;
        setProblem(refused);
        setOutcome(refused ? null : asError(error));
      }
    } finally {
      if (!request.signal.aborted) {
        setRunning(false);
      }
    }
  };

  const reportOf = (one: Outcome): string => {
    if (one === "not-set-up") {
      return test.credentialFirst[engine];
    }
    return one instanceof Error
      ? test.failed(reasonOf(one, shared))
      : inPlainWords(one.told, shared);
  };

  return (
    <form
      aria-labelledby={headingId}
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        void run();
      }}
    >
      <h3 id={headingId} className="source-heading">{test.title}</h3>
      <div className="flex gap-2.5">
        <input
          className="edit-input mt-0 min-w-0 flex-1"
          aria-label={test.words}
          aria-invalid={problem !== undefined}
          aria-describedby={problem && problemId}
          autoComplete="off"
          value={words}
          onChange={(event) => {
            setWords(event.target.value);
            setProblem(undefined);
            setOutcome(null);
          }}
        />
        <button type="submit" className="button" aria-busy={running}>
          {running ? test.running : test.run}
        </button>
      </div>
      {problem && (
        <p id={problemId} className="edit-problem">
          {inPlainWords(problem, shared)}
        </p>
      )}
      {isTavily && (
        <p className="edit-note source-note">{test.counts}</p>
      )}
      {/* Always there, so that a new text in it is announced. */}
      <p ref={reportRef} role="status" className="source-report">
        {outcome && reportOf(outcome)}
      </p>
    </form>
  );
}
