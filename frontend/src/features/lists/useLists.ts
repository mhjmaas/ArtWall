import { useEffect, useRef, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import { requestLists, type Lists } from "./api";

export interface ListsState {
  /** Null until they have loaded. */
  lists: Lists | null;
  loadError: string | null;
  reload: () => void;
  /** Why the last change was not saved. */
  changeError: string | null;
  /** A change is being saved. */
  changing: boolean;
  /** Save a change, and tell whether it was saved. */
  change: (request: () => Promise<Lists>) => Promise<boolean>;
}

/** Load the lists, and save each change as soon as it is made. */
export function useLists(): ListsState {
  const [lists, setLists] = useState<Lists | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [changeError, setChangeError] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(0);
  const [attempt, setAttempt] = useState(0);
  // One change at a time, in the order they were made.
  const changingRef = useRef<Promise<unknown>>(Promise.resolve());

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(null);
    requestLists(controller.signal).then(setLists, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setLoadError(reasonOf(reason));
      }
    });
    return () => controller.abort();
  }, [attempt]);

  const save = async (request: () => Promise<Lists>) => {
    try {
      setLists(await request());
      setChangeError(null);
      return true;
    } catch (reason: unknown) {
      setChangeError(`The change could not be saved. ${reasonOf(reason)}`);
      return false;
    } finally {
      setWaiting((count) => count - 1);
    }
  };

  return {
    lists,
    loadError,
    reload: () => setAttempt((count) => count + 1),
    changeError,
    changing: waiting > 0,
    change: (request) => {
      setWaiting((count) => count + 1);
      const saved = changingRef.current.then(() => save(request));
      changingRef.current = saved;
      return saved;
    },
  };
}
