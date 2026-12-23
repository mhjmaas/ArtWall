import { useEffect, useRef, useState } from "react";
import { fieldProblems, reasonOf } from "@/lib/api";
import {
  isConnected,
  requestWebSearch,
  saveLimits,
  switchWebSearch,
  type Engine,
  type WebSearch,
} from "./api";
import { useWebConnection, type WebConnection } from "./useWebConnection";

/** The month's limit that a service starts with, as the server has it. */
const PER_MONTH: Record<Engine, string> = { tavily: "900", searxng: "" };

interface Limits {
  per_work: string;
  per_month: string;
}

export interface WebSearchState {
  /** As it is stored. Null until it is loaded. */
  web: WebSearch | null;
  /** Why it could not be loaded. */
  loadError: string | null;
  replace: (web: WebSearch) => void;
  connection: WebConnection;
  /** Switch it on or off. Returns false when that needs a key or address first. */
  setEnabled: (enabled: boolean) => boolean;
  /** Why it could not be switched or saved. */
  error: string | null;
  limits: {
    /** What is in the form. */
    values: Limits;
    /** They are of the service that is in use, so they can change. */
    editable: boolean;
    changes: number;
    problems: Partial<Record<string, string>>;
    saving: boolean;
    change: (changes: Partial<Limits>) => void;
    /** Returns whether they were stored. */
    save: () => Promise<boolean>;
    reset: () => void;
  };
}

/** Load the settings of web search, and change them. */
export function useWebSearch(): WebSearchState {
  const [web, setWeb] = useState<WebSearch | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<Partial<Limits>>({});
  const [problems, setProblems] = useState<Partial<Record<string, string>>>({});
  const [saving, setSaving] = useState(false);
  const switchingRef = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    requestWebSearch(controller.signal).then(setWeb, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setLoadError(reasonOf(reason));
      }
    });
    return () => controller.abort();
  }, []);

  const connection = useWebConnection(web, setWeb);
  const editable = web?.engine === connection.engine;
  const stored: Limits = {
    per_work: String(web?.per_work ?? ""),
    per_month: editable
      ? String(web?.per_month ?? "")
      : PER_MONTH[connection.engine],
  };
  const values = editable ? { ...stored, ...draft } : stored;
  const changes = (["per_work", "per_month"] as const).filter(
    (name) => values[name].trim() !== stored[name],
  ).length;

  const reset = () => {
    setDraft({});
    setProblems({});
  };

  const save = async () => {
    if (saving || changes === 0) {
      return false;
    }
    setSaving(true);
    setError(null);
    try {
      setWeb(await saveLimits(values.per_work, values.per_month));
      reset();
      return true;
    } catch (reason: unknown) {
      const refused = fieldProblems(reason);
      setProblems(refused);
      if (Object.keys(refused).length === 0) {
        setError(`Web search could not be saved. ${reasonOf(reason)}`);
      }
      return false;
    } finally {
      setSaving(false);
    }
  };

  const setEnabled = (enabled: boolean) => {
    if (!web || (enabled && !isConnected(web))) {
      return false;
    }
    if (!switchingRef.current) {
      switchingRef.current = true;
      setError(null);
      switchWebSearch(enabled)
        .then(setWeb, (reason: unknown) =>
          setError(`Web search could not be switched. ${reasonOf(reason)}`),
        )
        .finally(() => {
          switchingRef.current = false;
        });
    }
    return true;
  };

  return {
    web,
    loadError,
    replace: setWeb,
    connection,
    setEnabled,
    error,
    limits: {
      values,
      editable,
      changes,
      problems,
      saving,
      change: (changed) => {
        if (!saving) {
          setDraft((latest) => ({ ...latest, ...changed }));
          setProblems({});
          setError(null);
        }
      },
      save,
      reset,
    },
  };
}
