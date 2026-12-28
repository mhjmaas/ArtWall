import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { useEffect, useState } from "react";
import { openEvents } from "@/lib/api";
import { asError, reasonOf } from "@/lib/requestErrors";
import { messages } from "./language/queue/messages";
import {
  askQueue,
  isQueueStatus,
  QUEUE_EVENTS,
  type QueueAction,
  type QueueState,
  type QueueStatus,
} from "./queueApi";

const RECONNECT_MS = 3000;

export interface Queue {
  /** Null until it is known. */
  status: QueueStatus | null;
  /** Why the last request failed, until the state is another one. */
  problem: string | null;
  /** A request is on its way. */
  asking: boolean;
  /** Does nothing while another request is on its way. */
  ask: (action: QueueAction) => void;
}

/** Follow the Curator's queue as it changes, and ask it to do something. */
export function useQueue(): Queue {
  const [status, setStatus] = useState<QueueStatus | null>(null);
  const { notDone } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [problem, setProblem] = useState<Error | null>(null);
  const [asking, setAsking] = useState(false);

  useEffect(() => {
    let source: EventSource;
    let reconnectTimer: number | undefined;
    let lastState: QueueState | undefined;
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
          // What failed was about the state before.
          if (told.state !== lastState) {
            lastState = told.state;
            setProblem(null);
          }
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
    problem: problem && notDone(reasonOf(problem, shared)),
    asking,
    ask: (action) => {
      if (asking) {
        return;
      }
      setAsking(true);
      setProblem(null);
      // The events tell what changed, also before this answer comes, so the
      // answer would only be older news.
      askQueue(action)
        .catch((reason: unknown) => setProblem(asError(reason)))
        .finally(() => setAsking(false));
    },
  };
}
