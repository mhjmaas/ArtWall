import { useId, useLayoutEffect, useRef } from "react";
import { useMessages } from "@/hooks/useMessages";
import type { SourceForm } from "@/features/lookup/sources/hooks/useSourceForm";
import { useSourceTest } from "@/features/lookup/sources/hooks/useSourceTest";
import { messages } from "./messages";

/** Runs one real search with what is in the form, and tells what came of it. */
export default function SourceTester({ form }: { form: SourceForm }) {
  const { words, setWords, wordsProblem, running, report, run } =
    useSourceTest(form);
  const { test } = useMessages(messages);
  const headingId = useId();
  const problemId = useId();
  const reportRef = useRef<HTMLParagraphElement>(null);
  useLayoutEffect(() => {
    if (report) {
      reportRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [report]);

  return (
    <form
      aria-labelledby={headingId}
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        run();
      }}
    >
      <h3 id={headingId} className="source-heading">{test.title}</h3>
      <div className="flex gap-2.5">
        <input
          className="edit-input mt-0 min-w-0 flex-1"
          aria-label={test.words}
          aria-invalid={wordsProblem !== undefined}
          aria-describedby={wordsProblem && problemId}
          autoComplete="off"
          value={words}
          onChange={(event) => setWords(event.target.value)}
        />
        <button type="submit" className="button" aria-busy={running}>
          {running ? test.running : test.run}
        </button>
      </div>
      {wordsProblem && (
        <p id={problemId} className="edit-problem">
          {wordsProblem}
        </p>
      )}
      {/* Always there, so that a new text in it is announced. */}
      <p ref={reportRef} role="status" className="source-report">
        {report}
      </p>
    </form>
  );
}
