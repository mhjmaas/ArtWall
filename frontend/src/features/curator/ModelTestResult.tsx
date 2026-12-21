import type { CuratorModel, ModelTest } from "./api";
import type { CuratorModelState } from "./useCuratorModel";

/** The button that tests the model, and what the last test found, line by line. */
export default function ModelTestResult({
  state,
  model,
}: {
  state: CuratorModelState;
  model: CuratorModel;
}) {
  const { testing, incomplete, testError, runTest, chooseAnyway } = state;
  const { test } = model;

  return (
    <div className="model-test">
      <button
        type="button"
        className="button self-start"
        aria-busy={testing}
        aria-disabled={testing}
        onClick={() => !testing && runTest()}
      >
        {testing ? "Testing the model…" : "Test the model"}
      </button>
      {/* Always there, so that a new result in it is announced. */}
      <div role="status" className="model-result">
        {testing ? (
          <p>
            It tries a few short requests and one long one, with made-up
            examples. A large model may take a few minutes.
          </p>
        ) : testError ? (
          <p className="edit-problem">{testError}</p>
        ) : incomplete && !model.connected ? (
          <b>Enter an address and a model first.</b>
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
            <span className="check-box" aria-hidden="true">
              {line.passed && (
                <svg
                  width="12"
                  height="12"
                  viewBox="0 0 12 12"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.4"
                >
                  <path d="M1.5 6.5l3 3 6-7" />
                </svg>
              )}
            </span>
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
