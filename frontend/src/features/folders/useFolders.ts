import { useEffect, useRef, useState } from "react";
import { reasonOf } from "@/lib/api";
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
export function useFolders(): FolderMarks {
  const [folders, setFolders] = useState<Folders | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [markError, setMarkError] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const [marked, setMarked] = useState(0);
  // One mark at a time, so that the last one made is the one that stays.
  const markingRef = useRef(Promise.resolve());

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(null);
    requestFolders(controller.signal).then(setFolders, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setLoadError(reasonOf(reason));
      }
    });
    return () => controller.abort();
  }, [attempt]);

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
