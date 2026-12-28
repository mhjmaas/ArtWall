import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import QueueBar from "./QueueBar";
import type { QueueAction, QueueStatus } from "./queueApi";
import { messages } from "./language/queue/messages";
import type { Queue } from "./useQueue";

interface QueueMenuProgressProps {
  status: QueueStatus;
  queue: Queue;
  /** What the user can do about the queue now, if anything. */
  offer: QueueAction | undefined;
}

/** Under the Curator in the menu: how far it is, with a way to pause it and go on. */
export default function QueueMenuProgress({
  status,
  queue,
  offer,
}: QueueMenuProgressProps) {
  const { actions, progress } = useMessages(messages);
  const { tryAgain } = useMessages(sharedMessages);
  const labels: Partial<Record<QueueAction, string>> = {
    pause: actions.pause,
    continue: actions.continue,
    "try-again": tryAgain,
  };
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
            {progress.doneOf(status.done, status.of)}
          </small>
        </div>
        {offer && (
          <button
            type="button"
            className="text-link"
            aria-busy={queue.asking}
            onClick={() => queue.ask(offer)}
          >
            {labels[offer]}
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
