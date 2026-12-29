import { useId } from "react";
import CheckMark from "@/components/CheckMark";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { keptWords } from "@/lib/told";
import type { CuratorModel, ModelTest } from "./api";
import { messages } from "./language/messages";
import type { CuratorModelState } from "./useCuratorModel";
import { WritingLine, WritingSample } from "./WritingResult";

/** The button that tests the model, and what the last test found, line by line. */
export default function ModelTestResult({
  state,
  model,
  whyNot,
}: {
  state: CuratorModelState;
  model: CuratorModel;
  /** Why the model cannot be tested now, or null when it can. */
  whyNot: string | null;
}) {
  const { testing, testError, runTest, chooseAnyway } = state;
  const { test } = model;
  const words = useMessages(messages).test;
  const reasonId = useId();
  const off = testing || whyNot !== null;

  return (
    <div className="model-test">
      <div className="model-try">
        <button
          type="button"
          className="button"
          aria-busy={testing}
          aria-disabled={off}
          aria-describedby={whyNot ? reasonId : undefined}
          onClick={() => !off && runTest()}
        >
          {testing ? words.running : words.run}
        </button>
        {!testing && whyNot && <span id={reasonId}>{whyNot}</span>}
      </div>
      {/* Always there, so that a new result in it is announced. */}
      <div role="status" className="model-result">
        {testing ? (
          <p>{words.about}</p>
        ) : testError ? (
          <p className="edit-problem">{testError}</p>
        ) : (
          test && (
            <TestLines
              test={test}
              useAnyway={model.use_anyway}
              onChooseAnyway={chooseAnyway}
            />
          )
        )}
      </div>
    </div>
  );
}

function TestLines({
  test,
  useAnyway,
  onChooseAnyway,
}: {
  test: ModelTest;
  useAnyway: boolean;
  onChooseAnyway: () => void;
}) {
  const words = useMessages(messages).test;
  const shared = useMessages(sharedMessages);
  const langOf = useLangOf();
  return (
    <>
      <b>{test.ready ? words.ready : words.notReady}</b>
      <ul className="model-lines">
        {test.lines.map((line) => (
          <li key={line.id} data-missed={!line.passed || undefined}>
            <CheckMark checked={line.passed} />
            <span>
              {words.line(
                line,
                line.note && keptWords(line.note, shared),
                (hidden) => (
                  <span className="sr-only">{hidden}</span>
                ),
                (small) => (
                  // What an earlier Artwall kept as a sentence is in English.
                  <small
                    lang={
                      typeof line.note === "string" ? langOf("en") : undefined
                    }
                  >
                    {small}
                  </small>
                ),
              )}
            </span>
          </li>
        ))}
        <WritingLine writing={test.writing} />
      </ul>
      <WritingSample writing={test.writing} />
      {!test.ready &&
        (useAnyway ? (
          <p>{words.usedAnyway}</p>
        ) : (
          <div className="model-anyway">
            <span>{words.canUseAnyway}</span>
            <button type="button" className="button" onClick={onChooseAnyway}>
              {words.useAnyway}
            </button>
          </div>
        ))}
    </>
  );
}
