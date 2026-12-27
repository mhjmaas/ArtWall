import { useEffect, useRef, useState } from "react";
import { useSaveQueue } from "@/features/lookup/useSaveQueue";
import { reasonOf } from "@/lib/requestErrors";
import { requestSources, switchSource, type Source } from "@/features/lookup/sources/api";

export interface SourceListState {
  /** In search order. Null until they are loaded. */
  list: Source[] | null;
  change: (change: (list: Source[]) => Source[]) => void;
  loadError: string | null;
  reload: () => void;
  /** Put a source as it is stored now in the place of what was known of it. */
  replace: (source: Source) => void;
  /**
   * Store something of a source, after everything that is being stored already. The
   * server takes all settings of a source at once, so the request gets them as they
   * are stored by then. Rejects as the request does.
   */
  update: (
    id: string,
    request: (stored: Source) => Promise<Source>,
  ) => Promise<void>;
  setEnabled: (source: Source, enabled: boolean) => void;
  /** Why the last one could not be switched. */
  error: string | null;
  /** The one that the error is about. */
  errorId: string | null;
}

/** Load the metadata sources, and switch them on and off. */
export function useSourceList(): SourceListState {
  const [list, setList] = useState<Source[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [failed, setFailed] = useState<{ id: string; error: string } | null>(
    null,
  );
  // As it is now, for requests that wait for others.
  const listRef = useRef(list);
  const queue = useSaveQueue();
  const switchingRef = useRef(new Set<string>());

  const keep = (latest: Source[]) => {
    listRef.current = latest;
    setList(latest);
  };

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(null);
    requestSources(controller.signal).then(keep, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setLoadError(reasonOf(reason));
      }
    });
    return () => controller.abort();
  }, [attempt]);

  const change = (changed: (list: Source[]) => Source[]) => {
    if (listRef.current) {
      keep(changed(listRef.current));
    }
  };
  const replace = (saved: Source) =>
    change((latest) =>
      latest.map((one) => (one.id === saved.id ? saved : one)),
    );

  const update: SourceListState["update"] = (id, request) =>
    queue(async () => {
      const stored = listRef.current?.find((one) => one.id === id);
      if (!stored) {
        throw new Error("This source is not there any more.");
      }
      replace(await request(stored));
    });

  const setEnabled = async (switched: Source, enabled: boolean) => {
    const { id, name } = switched;
    const switching = switchingRef.current;
    if (switching.has(id)) {
      return;
    }
    switching.add(id);
    setFailed(null);
    try {
      await update(id, () => switchSource(id, enabled));
    } catch (reason: unknown) {
      setFailed({
        id,
        error: `${name} could not be switched. ${reasonOf(reason)}`,
      });
    } finally {
      switching.delete(id);
    }
  };

  return {
    list,
    change,
    loadError,
    reload: () => setAttempt((count) => count + 1),
    replace,
    update,
    setEnabled: (source, enabled) => void setEnabled(source, enabled),
    error: failed?.error ?? null,
    errorId: failed?.id ?? null,
  };
}
