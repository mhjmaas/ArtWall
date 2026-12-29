import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import QueueBar from "./QueueBar";
import type { QueueAction, QueueStatus } from "./queueApi";
import { messages } from "./language/queue/messages";
import { countedOf } from "./queueWords";
import type { Queue } from "./useQueue";

/** What the menu can offer to do about the queue. */
export type QueueOffer = Extract<
  QueueAction,
  "pause" | "continue" | "try-again"
>;

interface QueueMenuProgressProps {
  status: QueueStatus;
  queue: Queue;
  /** What the user can do about the queue now, if anything. */
  offer: QueueOffer | undefined;
}

/** Under the Curator in the menu: how far it is, with a way to pause it and go on. */
export default function QueueMenuProgress({
  status,
  queue,
  offer,
}: QueueMenuProgressProps) {
  const { actions, progress, translating } = useMessages(messages);
  const counted = countedOf(status);
  const { tryAgain } = useMessages(sharedMessages);
  const labels: Record<QueueOffer, string> = {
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
        {counted && (
          <div>
            <QueueBar counted={counted} />
            <small>
              {counted.areNames
                ? translating.namesDone(counted.done, counted.of)
                : progress.doneOf(counted.done, counted.of)}
            </small>
          </div>
        )}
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
