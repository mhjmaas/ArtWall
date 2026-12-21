import type { ProposingStatus } from "./proposalApi";
import { count } from "./wording";

interface ProposalProgressProps {
  status: ProposingStatus;
  /** What the button that stops it says. */
  stopLabel: string;
  onStop: () => void;
}

/** How far the Curator is while it studies the art, with its latest steps. */
export default function ProposalProgress({
  status,
  stopLabel,
  onStop,
}: ProposalProgressProps) {
  const { folders, folders_seen: seen, steps } = status;
  const share = folders ? Math.round((seen / folders) * 100) : 0;
  return (
    <section className="proposal" aria-labelledby="proposal-progress">
      <h2 id="proposal-progress">The Curator is studying your art</h2>
      <p className="proposal-soft">
        It decides how much to look at, and covers most of your art.
      </p>
      <div role="status">
        <p className="proposal-count">
          <span className="sr-only">Looked at </span>
          {count(seen)} <span>of {count(folders)} folders</span>
        </p>
        <div
          className="proposal-bar"
          role="img"
          aria-label={`${share} percent of the folders`}
        >
          <i style={{ width: `${share}%` }} />
        </div>
        <p className="proposal-soft proposal-works">
          {count(status.works_seen)} {status.works_seen === 1 ? "work" : "works"}{" "}
          looked at, in folders that hold {status.percent}% of your art
        </p>
      </div>
      <h3>Just now</h3>
      {steps.length ? (
        <ul className="proposal-steps" aria-label="Latest steps">
          {steps.map((step, index) => (
            // The same step can be taken twice in a row.
            <li key={`${index} ${step}`}>
              <span className="check-box" aria-hidden="true">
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
              </span>
              {step}
            </li>
          ))}
        </ul>
      ) : (
        <p className="proposal-soft">Starting…</p>
      )}
      <div className="proposal-actions">
        <button type="button" className="button" onClick={onStop}>
          {stopLabel}
        </button>
      </div>
    </section>
  );
}
