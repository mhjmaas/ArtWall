import { useEffect, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import { requestFileNames, switchFileNames, type FileNames } from "./api";

export interface FileNamesState {
  /** Null until it has loaded. */
  names: FileNames | null;
  loadError: string | null;
  reload: () => void;
  /** Why it could not be switched. */
  switchError: string | null;
  /** What it is being switched to, or null. */
  switchingTo: boolean | null;
  change: (read: boolean) => void;
}

/** Load whether file names are read, and switch that. */
export function useFileNames(): FileNamesState {
  const [names, setNames] = useState<FileNames | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [switchingTo, setSwitchingTo] = useState<boolean | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(null);
    requestFileNames(controller.signal).then(setNames, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setLoadError(reasonOf(reason));
      }
    });
    return () => controller.abort();
  }, [attempt]);

  const change = (read: boolean) => {
    if (switchingTo !== null) {
      return;
    }
    setSwitchError(null);
    setSwitchingTo(read);
    switchFileNames(read)
      .then(setNames, (reason: unknown) => setSwitchError(reasonOf(reason)))
      .finally(() => setSwitchingTo(null));
  };

  return {
    names,
    loadError,
    reload: () => setAttempt((count) => count + 1),
    switchError,
    switchingTo,
    change,
  };
}
