import TakenStep from "@/components/TakenStep";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/lists/messages";
import type { ProposingStatus } from "./api";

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
  const { progress } = useMessages(messages);
  const { folders, folders_seen: seen, steps } = status;
  const share = folders ? Math.round((seen / folders) * 100) : 0;
  return (
    <section className="proposal" aria-labelledby="proposal-progress">
      <h2 id="proposal-progress">{progress.title}</h2>
      <p className="proposal-soft">{progress.about}</p>
      <div role="status">
        <p className="proposal-count">
          {progress.folders(
            seen,
            folders,
            (unseen) => (
              <span className="sr-only">{unseen}</span>
            ),
            (small) => (
              <span>{small}</span>
            ),
          )}
        </p>
        <div
          className="proposal-bar"
          role="img"
          aria-label={progress.share(share)}
        >
          <i style={{ width: `${share}%` }} />
        </div>
        <p className="proposal-soft proposal-works">
          {progress.works(status.works_seen, status.percent)}
        </p>
      </div>
      <h3>{progress.justNow}</h3>
      {steps.length ? (
        <ul className="proposal-steps" aria-label={progress.steps}>
          {steps.map((step, index) => (
            // The same step can be taken twice in a row.
            <TakenStep
              key={`${index} ${JSON.stringify(step.told)}`}
              step={step}
            />
          ))}
        </ul>
      ) : (
        <p className="proposal-soft">{progress.starting}</p>
      )}
      <div className="proposal-actions">
        <button type="button" className="button" onClick={onStop}>
          {stopLabel}
        </button>
      </div>
    </section>
  );
}
