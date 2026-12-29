import { useEffect, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import {
  requestWebSearch,
  saveLimits,
  switchWebSearch,
  type Engine,
  type WebSearch,
} from "./api";
import { useSaveQueue } from "@/features/lookup/useSaveQueue";
import type { FieldTexts } from "@/features/lookup/useSavedFields";
import { messages } from "./messages";
import { useWebConnection, type WebConnection } from "./useWebConnection";

/** The month's limit that a service starts with, as the server has it. */
const PER_MONTH: Record<Engine, string> = { tavily: "900", searxng: "" };

export interface WebSearchState {
  /** As it is stored. Null until it is loaded. */
  web: WebSearch | null;
  /** Why it could not be loaded. */
  loadError: Error | null;
  replace: (web: WebSearch) => void;
  connection: WebConnection;
  /** Only once there is a key or an address that works. */
  setEnabled: (enabled: boolean) => void;
  /** Why it could not be switched, in words. */
  error: string | null;
  limits: {
    /** Of the service that is in use. */
    stored: FieldTexts;
    /** What the service that is shown starts with, while it is not in use yet. */
    starting: FieldTexts | null;
    /** Store those that differ. Rejects when that fails. */
    save: (values: FieldTexts) => Promise<void>;
  };
}

interface Limits {
  per_work: string;
  per_month: string;
}

/** The limits as a form has them, where an empty one is no limit. */
const limitsOf = (web: WebSearch | null): FieldTexts & Limits => ({
  per_work: String(web?.per_work ?? ""),
  per_month: String(web?.per_month ?? ""),
});

/** Load the settings of web search, and change them. */
export function useWebSearch(): WebSearchState {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [web, setWeb] = useState<WebSearch | null>(null);
  const [loadError, setLoadError] = useState<Error | null>(null);
  const [notSwitched, setNotSwitched] = useState<Error | null>(null);
  // As it is now, for a save that waits for the one before.
  const webRef = useRef(web);
  // The server tells all of it each time, so what changes it waits for the one before.
  const queue = useSaveQueue();
  const switchingRef = useRef(false);

  const keep = (latest: WebSearch) => {
    webRef.current = latest;
    setWeb(latest);
  };

  useEffect(() => {
    const controller = new AbortController();
    requestWebSearch(controller.signal).then(keep, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setLoadError(asError(reason));
      }
    });
    return () => controller.abort();
  }, []);

  const connection = useWebConnection(web, keep);
  const setEnabled = (enabled: boolean) => {
    if (switchingRef.current) {
      return;
    }
    switchingRef.current = true;
    setNotSwitched(null);
    queue(() => switchWebSearch(enabled).then(keep))
      .catch((reason: unknown) => setNotSwitched(asError(reason)))
      .finally(() => {
        switchingRef.current = false;
      });
  };

  return {
    web,
    loadError,
    replace: keep,
    connection,
    setEnabled,
    error: notSwitched && words.notSwitched(reasonOf(notSwitched, shared)),
    limits: {
      stored: limitsOf(web),
      starting:
        web?.engine === connection.engine
          ? null
          : { ...limitsOf(web), per_month: PER_MONTH[connection.engine] },
      save: (values) =>
        queue(async () => {
          const stored = limitsOf(webRef.current);
          // The server takes both together.
          const { per_work, per_month } = { ...stored, ...values };
          if (
            per_work.trim() !== stored.per_work ||
            per_month.trim() !== stored.per_month
          ) {
            keep(await saveLimits(per_work, per_month));
          }
        }),
    },
  };
}
