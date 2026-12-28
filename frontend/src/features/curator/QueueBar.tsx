import { useMessages } from "@/hooks/useMessages";
import { messages } from "./language/queue/messages";
import type { QueueStatus } from "./queueApi";
import { shareDone } from "./queueWords";

/** How far the Curator is through the queue, as a bar. */
export default function QueueBar({ status }: { status: QueueStatus }) {
  const { progress } = useMessages(messages);
  const share = shareDone(status);
  return (
    <div className="queue-bar" role="img" aria-label={progress.share(share)}>
      {/* Never empty, so that it looks like a bar from the start. */}
      <i style={{ width: `${Math.max(share, 0.6)}%` }} />
    </div>
  );
}
