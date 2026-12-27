import { useEffect, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import { patiently } from "@/features/adding/sending/patience";
import { requestFoldersToChoose, type FolderToChoose } from "@/features/adding/savingApi";

export interface FoldersToChoose {
  /** Null until they have loaded, which takes long on some network shares. */
  folders: FolderToChoose[] | null;
  error: string | null;
  reload: () => void;
}

/** Load the folders that are on the disk now, once there is a picture to add. */
export function useFoldersToChoose(needed: boolean): FoldersToChoose {
  const [folders, setFolders] = useState<FolderToChoose[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!needed) {
      return;
    }
    const controller = new AbortController();
    setError(null);
    const { signal } = controller;
    // Artwall may be starting again just now.
    patiently(() => requestFoldersToChoose(signal), () => undefined, signal).then(
      setFolders,
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setError(reasonOf(reason));
        }
      },
    );
    return () => controller.abort();
  }, [needed, attempt]);
  return { folders, error, reload: () => setAttempt((count) => count + 1) };
}
