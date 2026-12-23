import { useEffect, useRef, useState } from "react";
import { reasonOf } from "@/lib/api";
import { requestSources, switchSource, type Source } from "@/features/lookup/sources/api";

export interface SourceListState {
  /** In search order. Null until they are loaded. */
  list: Source[] | null;
  change: (change: (list: Source[]) => Source[]) => void;
  loadError: string | null;
  reload: () => void;
  /** Put a source as it is stored now in the place of what was known of it. */
  replace: (source: Source) => void;
  setEnabled: (source: Source, enabled: boolean) => void;
  /** Why the last one could not be switched. */
  error: string | null;
  setError: (error: string | null) => void;
}

/** Load the metadata sources, and switch them on and off. */
export function useSourceList(
  onLoaded?: (list: Source[]) => void,
): SourceListState {
  const [list, setList] = useState<Source[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const switchingRef = useRef(new Set<string>());

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(null);
    requestSources(controller.signal).then(
      (loaded) => {
        setList(loaded);
        onLoaded?.(loaded);
      },
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setLoadError(reasonOf(reason));
        }
      },
    );
    return () => controller.abort();
  }, [attempt]);

  const change = (changed: (list: Source[]) => Source[]) =>
    setList((latest) => latest && changed(latest));
  const replace = (saved: Source) =>
    change((latest) =>
      latest.map((one) => (one.id === saved.id ? saved : one)),
    );

  const setEnabled = async (switched: Source, enabled: boolean) => {
    const switching = switchingRef.current;
    if (switching.has(switched.id)) {
      return;
    }
    switching.add(switched.id);
    setError(null);
    try {
      replace(await switchSource(switched.id, enabled));
    } catch (reason: unknown) {
      setError(`${switched.name} could not be switched. ${reasonOf(reason)}`);
    } finally {
      switching.delete(switched.id);
    }
  };

  return {
    list,
    change,
    loadError,
    reload: () => setAttempt((count) => count + 1),
    replace,
    setEnabled: (source, enabled) => void setEnabled(source, enabled),
    error,
    setError,
  };
}
