import { useEffect, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import {
  requestEntries,
  requestLog,
  switchLog,
  type CuratorLog,
  type LogEntry,
} from "./api";

export interface CuratorLogState {
  /** Null until it has loaded. */
  log: CuratorLog | null;
  loadError: string | null;
  switchError: string | null;
  /** The log is being switched, which one click at a time does. */
  switching: boolean;
  flip: () => void;
  /** The task that is shown in full: the chosen one, or else the latest. */
  shownId: string | null;
  show: (taskId: string) => void;
  /** Its entries, null while they load. */
  entries: LogEntry[] | null;
  entriesError: string | null;
}

/** Load the Curator's log, switch it, and the entries of the task that is shown. */
export function useCuratorLog(): CuratorLogState {
  const [log, setLog] = useState<CuratorLog | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const [switching, setSwitching] = useState(false);
  const [chosenId, setChosenId] = useState<string | null>(null);
  const [shown, setShown] = useState<{
    id: string;
    entries: LogEntry[] | null;
    error: string | null;
  } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    requestLog(controller.signal).then(setLog, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setLoadError(reasonOf(reason));
      }
    });
    return () => controller.abort();
  }, []);

  const tasks = log?.tasks ?? [];
  const shownId =
    tasks.find((task) => task.id === chosenId)?.id ?? tasks[0]?.id ?? null;

  useEffect(() => {
    if (shownId === null) {
      return;
    }
    const controller = new AbortController();
    setShown({ id: shownId, entries: null, error: null });
    requestEntries(shownId, controller.signal).then(
      (entries) => setShown({ id: shownId, entries, error: null }),
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setShown({ id: shownId, entries: null, error: reasonOf(reason) });
        }
      },
    );
    return () => controller.abort();
  }, [shownId]);

  const flip = () => {
    if (!log || switching) {
      return;
    }
    setSwitchError(null);
    setSwitching(true);
    // In the same update as what came of it, so that the switch is ready at once.
    switchLog(!log.on).then(
      (switched) => {
        setLog(switched);
        setSwitching(false);
      },
      (reason: unknown) => {
        setSwitchError(reasonOf(reason));
        setSwitching(false);
      },
    );
  };

  const current = shown?.id === shownId ? shown : null;
  return {
    log,
    loadError,
    switchError,
    switching,
    flip,
    shownId,
    show: setChosenId,
    entries: current?.entries ?? null,
    entriesError: current?.error ?? null,
  };
}
