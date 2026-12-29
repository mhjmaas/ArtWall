import { useMessages } from "@/hooks/useMessages";
import { messages } from "./language/queue/messages";
import { shareDone, type Counted } from "./queueWords";

/** How far the Curator is through the queue, as a bar. */
export default function QueueBar({ counted }: { counted: Counted }) {
  const { progress } = useMessages(messages);
  const share = shareDone(counted);
  return (
    <div className="queue-bar" role="img" aria-label={progress.share(share)}>
      {/* Never empty, so that it looks like a bar from the start. */}
      <i style={{ width: `${Math.max(share, 0.6)}%` }} />
    </div>
  );
}
