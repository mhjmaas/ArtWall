import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { useEffect, useState } from "react";
import { asError, reasonOf } from "@/lib/requestErrors";
import { askQueue, requestQueue } from "./queueApi";
import { messages } from "./language/queue/messages";

/**
 * After the user marked folders, once the Curator's first run has started: asks
 * whether to curate the art that it has not looked at yet. "Not now" leaves them
 * Not curated.
 */
export default function CurateMore({ marked }: { marked: number }) {
  const { newArt } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [more, setMore] = useState(0);
  const [problem, setProblem] = useState<Error | null>(null);

  useEffect(() => {
    if (!marked) {
      return;
    }
    const controller = new AbortController();
    requestQueue(controller.signal).then(
      (status) => setMore(status.started ? status.more : 0),
      // Without the question, nothing is curated that the user did not ask for.
      () => setMore(0),
    );
    return () => controller.abort();
  }, [marked]);

  if (!more) {
    return null;
  }
  const curate = () => {
    setProblem(null);
    askQueue("more").then(
      () => setMore(0),
      (reason: unknown) => setProblem(asError(reason)),
    );
  };
  return (
    <div className="curate-more" role="status">
      <span>
        <b>{newArt.ask(more)}</b> {newArt.why}
        {problem && (
          <span role="alert">
            {" "}
            {newArt.notAdded(reasonOf(problem, shared))}
          </span>
        )}
      </span>
      <button type="button" className="text-link" onClick={curate}>
        {newArt.curate}
      </button>
      <button type="button" className="text-link" onClick={() => setMore(0)}>
        {newArt.notNow}
      </button>
    </div>
  );
}
