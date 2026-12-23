import QueueBar from "./QueueBar";
import type { QueueAction, QueueStatus } from "./queueApi";
import { count, works } from "./queueWords";
import type { Queue } from "./useQueue";

interface QueueMenuProgressProps {
  status: QueueStatus;
  queue: Queue;
  /** What the user can do about the queue now, if anything. */
  offer: { label: string; action: QueueAction } | undefined;
}

/** Under the Curator in the menu: how far it is, with a way to pause it and go on. */
export default function QueueMenuProgress({
  status,
  queue,
  offer,
}: QueueMenuProgressProps) {
  const standsStill = status.state === "paused" || status.state === "lost";
  return (
    <>
      <div
        className="curator-menu-progress"
        data-still={standsStill || undefined}
      >
        <div>
          <QueueBar status={status} />
          <small>
            {count(status.done)} of {works(status.of)}
          </small>
        </div>
        {offer && (
          <button
            type="button"
            className="text-link"
            aria-busy={queue.asking}
            onClick={() => queue.ask(offer.action)}
          >
            {offer.label}
          </button>
        )}
      </div>
      {queue.problem && (
        <p role="alert" className="curator-menu-problem">
          {queue.problem}
        </p>
      )}
    </>
  );
}
