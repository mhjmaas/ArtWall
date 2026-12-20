import { useEffect, useState } from "react";
import { requestSender, senderReason, type Sender } from "./sendApi";

export interface LoadedSender {
  /** Null until it has loaded. */
  sender: Sender | null;
  error: string | null;
  retry: () => void;
}

/** Ask what the sender offers, once someone wants to know. */
export function useSender(wanted: boolean): LoadedSender {
  const [sender, setSender] = useState<Sender | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loading = wanted && !sender && !error;

  useEffect(() => {
    if (!loading) {
      return;
    }
    const controller = new AbortController();
    requestSender({ signal: controller.signal })
      .then((loaded) => {
        if (!controller.signal.aborted) {
          setSender(loaded);
        }
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setError(`The mats could not be loaded. ${senderReason(reason)}`);
        }
      });
    return () => controller.abort();
  }, [loading]);

  return { sender, error, retry: () => setError(null) };
}
