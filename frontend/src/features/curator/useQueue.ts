import { useEffect, useState } from "react";
import { openEvents, reasonOf } from "@/lib/api";
import {
  askQueue,
  isQueueStatus,
  QUEUE_EVENTS,
  type QueueAction,
  type QueueStatus,
} from "./queueApi";

const RECONNECT_MS = 3000;

export interface Queue {
  /** Null until it is known. */
  status: QueueStatus | null;
  /** Why the last request failed. */
  problem: string | null;
  /** A request is on its way. */
  asking: boolean;
  ask: (action: QueueAction) => void;
}

/** Follow the Curator's queue as it changes, and ask it to do something. */
export function useQueue(): Queue {
  const [status, setStatus] = useState<QueueStatus | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);

  useEffect(() => {
    let source: EventSource;
    let reconnectTimer: number | undefined;
    const connect = () => {
      source = openEvents(QUEUE_EVENTS);
      source.onmessage = (event: MessageEvent<string>) => {
        let told: unknown;
        try {
          told = JSON.parse(event.data);
        } catch {
          // Not a status. The next event tells it again.
          return;
        }
        if (isQueueStatus(told)) {
          setStatus(told);
        }
      };
      source.onerror = () => {
        if (source.readyState === EventSource.CLOSED) {
          reconnectTimer = window.setTimeout(connect, RECONNECT_MS);
        }
      };
    };
    connect();
    return () => {
      window.clearTimeout(reconnectTimer);
      source.close();
    };
  }, []);

  return {
    status,
    problem,
    asking,
    ask: (action) => {
      setAsking(true);
      setProblem(null);
      // The events tell what changed, also before this answer comes, so the
      // answer would only be older news.
      askQueue(action)
        .catch((reason: unknown) =>
          setProblem(`The Curator could not do that. ${reasonOf(reason)}`),
        )
        .finally(() => setAsking(false));
    },
  };
}
