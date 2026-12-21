import { useId } from "react";
import CheckMark from "@/components/CheckMark";
import type { CuratorModel, ModelTest } from "./api";
import type { CuratorModelState } from "./useCuratorModel";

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
          {testing ? "Testing the model…" : "Test the model"}
        </button>
        {!testing && whyNot && <span id={reasonId}>{whyNot}</span>}
      </div>
      {/* Always there, so that a new result in it is announced. */}
      <div role="status" className="model-result">
        {testing ? (
          <p>
            It tries a few short requests and one long one, with made-up
            examples. A large model may take a few minutes.
          </p>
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
  return (
    <>
      <b>{test.summary}</b>
      <ul className="model-lines">
        {test.lines.map((line) => (
          <li key={line.id} data-missed={!line.passed || undefined}>
            <CheckMark checked={line.passed} />
            <span>
              <span className="sr-only">
                {line.passed ? "Passed: " : "Missed: "}
              </span>
              {line.name}
              {line.note && <small> {line.note}</small>}
            </span>
          </li>
        ))}
      </ul>
      {!test.ready &&
        (useAnyway ? (
          <p>You chose to use it anyway. This note goes away once a test passes.</p>
        ) : (
          <div className="model-anyway">
            <span>
              You can still use it. The Curator may then stop with many works
              unfinished.
            </span>
            <button type="button" className="button" onClick={onChooseAnyway}>
              Use it anyway
            </button>
          </div>
        ))}
    </>
  );
}
