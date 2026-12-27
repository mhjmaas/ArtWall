import { useEffect, useId, useRef, useState } from "react";
import { fieldProblems, reasonOf } from "@/lib/requestErrors";
import { isStored, testWebSearch, type Engine, type WebSearch } from "./api";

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
  const [words, setWords] = useState("die welle hagemeister");
  const [problem, setProblem] = useState<string>();
  const [running, setRunning] = useState(false);
  const [report, setReport] = useState<string | null>(null);
  const requestRef = useRef<AbortController | null>(null);
  const reportRef = useRef<HTMLParagraphElement>(null);
  const headingId = useId();
  const problemId = useId();
  useEffect(() => () => requestRef.current?.abort(), []);
  useEffect(() => {
    if (report) {
      reportRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [report]);

  const isTavily = engine === "tavily";

  const run = async () => {
    if (running) {
      return;
    }
    if (!isStored(web, engine)) {
      setReport(isTavily ? "Enter your key first." : "Enter the address first.");
      return;
    }
    const request = new AbortController();
    requestRef.current = request;
    setRunning(true);
    setReport(null);
    try {
      const { message, web_search } = await testWebSearch(words, request.signal);
      if (!request.signal.aborted) {
        onTested(web_search);
        setReport(message);
      }
    } catch (error: unknown) {
      if (!request.signal.aborted) {
        const refused = fieldProblems(error).words;
        setProblem(refused);
        setReport(
          refused ? null : `The test could not run. ${reasonOf(error)}`,
        );
      }
    } finally {
      if (!request.signal.aborted) {
        setRunning(false);
      }
    }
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
      <h3 id={headingId} className="source-heading">Try it</h3>
      <div className="flex gap-2.5">
        <input
          className="edit-input mt-0 min-w-0 flex-1"
          aria-label="Words to search for"
          aria-invalid={problem !== undefined}
          aria-describedby={problem && problemId}
          autoComplete="off"
          value={words}
          onChange={(event) => {
            setWords(event.target.value);
            setProblem(undefined);
            setReport(null);
          }}
        />
        <button type="submit" className="button" aria-busy={running}>
          {running ? "Testing…" : "Test search"}
        </button>
      </div>
      {problem && (
        <p id={problemId} className="edit-problem">
          {problem}
        </p>
      )}
      {isTavily && (
        <p className="edit-note source-note">A test counts as one search.</p>
      )}
      {/* Always there, so that a new text in it is announced. */}
      <p ref={reportRef} role="status" className="source-report">
        {report}
      </p>
    </form>
  );
}
