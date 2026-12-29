import { useEffect, useState } from "react";
import { asError } from "@/lib/requestErrors";
import { requestModel, type CuratorModel } from "./api";

/** The Curator's model as it is stored, once it has loaded, or why it did not. */
export function useStoredModel(): {
  model: CuratorModel | null;
  error: Error | null;
} {
  const [model, setModel] = useState<CuratorModel | null>(null);
  const [error, setError] = useState<Error | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    requestModel(controller.signal).then(setModel, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setError(asError(reason));
      }
    });
    return () => controller.abort();
  }, []);
  return { model, error };
}
