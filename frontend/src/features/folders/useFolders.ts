import { useEffect, useRef, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import type { Kind } from "@/lib/completeArtwork";
import { markFolder, requestFolders, type Folders } from "./api";

export interface FolderMarks {
  /** Null until they have loaded. */
  folders: Folders | null;
  loadError: string | null;
  reload: () => void;
  /** Why the last mark was not saved. */
  markError: string | null;
  /** A mark is being saved. */
  marking: boolean;
  /** How many marks were saved, so that others can follow. */
  marked: number;
  /** Mark what a folder holds, or let it follow the one around it with null. */
  mark: (folder: string, kind: Kind | null) => void;
}

/** Load the folders, and save each mark as soon as it is made. */
export function useFolders(
  /** The catalog's snapshot, to load them again when it changes. */
  snapshot?: number | null,
): FolderMarks {
  const [folders, setFolders] = useState<Folders | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [markError, setMarkError] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const [marked, setMarked] = useState(0);
  // One mark at a time, so that the last one made is the one that stays. Loading takes
  // its turn too, or an older answer would show the marks from before.
  const markingRef = useRef(Promise.resolve());

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setLoadError(null);
    const load = async () => {
      try {
        const loaded = await requestFolders(signal);
        if (!signal.aborted) {
          setFolders(loaded);
        }
      } catch (reason: unknown) {
        if (!signal.aborted) {
          setLoadError(reasonOf(reason));
        }
      }
    };
    markingRef.current = markingRef.current.then(load);
    return () => controller.abort();
  }, [attempt, snapshot]);

  const save = async (folder: string, kind: Kind | null) => {
    try {
      setFolders(await markFolder(folder, kind));
      setMarkError(null);
      setMarked((count) => count + 1);
    } catch (reason: unknown) {
      setMarkError(`The mark could not be saved. ${reasonOf(reason)}`);
    } finally {
      setWaiting((count) => count - 1);
    }
  };

  return {
    folders,
    loadError,
    reload: () => setAttempt((count) => count + 1),
    markError,
    marking: waiting > 0,
    marked,
    mark: (folder, kind) => {
      setWaiting((count) => count + 1);
      markingRef.current = markingRef.current.then(() => save(folder, kind));
    },
  };
}
