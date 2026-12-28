import { useEffect, useState } from "react";
import { asError } from "@/lib/requestErrors";
import { requestSender, type Sender } from "./api";

export interface LoadedSender {
  /** Null until it has loaded. */
  sender: Sender | null;
  /** Why the mats are not known. */
  error: Error | null;
  retry: () => void;
}

interface Answer {
  frameId: string | null;
  artworkId: string | undefined;
  sender: Sender | null;
  error: Error | null;
}

/** Ask which mats a Frame has, once someone wants to know. Without a Frame, that is
 * a sample. The mats of another one are never shown in their place. When an artwork
 * is given, the answer includes the mat that it starts with on that Frame. */
export function useSender(
  frameId: string | null,
  artworkId: string | undefined,
  wanted: boolean,
): LoadedSender {
  const [answer, setAnswer] = useState<Answer | null>(null);
  const current =
    answer?.frameId === frameId && answer?.artworkId === artworkId ? answer : null;
  const loading = wanted && !current;

  useEffect(() => {
    if (!loading) {
      return;
    }
    const controller = new AbortController();
    requestSender(frameId, artworkId, { signal: controller.signal })
      .then((sender) => {
        if (!controller.signal.aborted) {
          setAnswer({ frameId, artworkId, sender, error: null });
        }
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setAnswer({
            frameId,
            artworkId,
            sender: null,
            error: asError(reason),
          });
        }
      });
    return () => controller.abort();
  }, [loading, frameId, artworkId]);

  return {
    sender: current?.sender ?? null,
    error: current?.error ?? null,
    retry: () => setAnswer(null),
  };
}
