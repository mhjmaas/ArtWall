import { useEffect, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import { askQueue, requestQueue } from "./queueApi";
import { works } from "./queueWords";

/**
 * After the user marked folders, once the Curator's first run has started: asks
 * whether to curate the art that it has not looked at yet. "Not now" leaves them
 * Not curated.
 */
export default function CurateMore({ marked }: { marked: number }) {
  const [more, setMore] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);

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
      (reason: unknown) =>
        setProblem(`They could not be added. ${reasonOf(reason)}`),
    );
  };
  return (
    <div className="curate-more" role="status">
      <span>
        <b>Curate {works(more).replace(" ", " more ")}?</b> The Curator has not
        looked at them yet.
        {problem && <span role="alert"> {problem}</span>}
      </span>
      <button type="button" className="text-link" onClick={curate}>
        Curate them
      </button>
      <button type="button" className="text-link" onClick={() => setMore(0)}>
        Not now
      </button>
    </div>
  );
}
