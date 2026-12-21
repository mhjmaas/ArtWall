import { useEffect, useState } from "react";
import { requestSender, senderReason, type Sender } from "./api";

export interface LoadedSender {
  /** Null until it has loaded. */
  sender: Sender | null;
  error: string | null;
  retry: () => void;
}

interface Answer {
  frameId: string | null;
  sender: Sender | null;
  error: string | null;
}

/** Ask which mats a Frame has, once someone wants to know. Without a Frame, that is
 * a sample. The mats of another one are never shown in their place. */
export function useSender(
  frameId: string | null,
  wanted: boolean,
): LoadedSender {
  const [answer, setAnswer] = useState<Answer | null>(null);
  const current = answer?.frameId === frameId ? answer : null;
  const loading = wanted && !current;

  useEffect(() => {
    if (!loading) {
      return;
    }
    const controller = new AbortController();
    requestSender(frameId, { signal: controller.signal })
      .then((sender) => {
        if (!controller.signal.aborted) {
          setAnswer({ frameId, sender, error: null });
        }
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setAnswer({
            frameId,
            sender: null,
            error: `The mats could not be loaded. ${senderReason(reason)}`,
          });
        }
      });
    return () => controller.abort();
  }, [loading, frameId]);

  return {
    sender: current?.sender ?? null,
    error: current?.error ?? null,
    retry: () => setAnswer(null),
  };
}
