import { useEffect, useState } from "react";
import { requestName, type NameToGet } from "./savingApi";

/** Ask the server what the picture would be called in a folder. Null until it told,
 * and when it cannot tell: saving it says why. */
export function useNameToGet(
  id: string | null,
  folder: string | null,
): NameToGet | null {
  const [found, setFound] = useState<{
    id: string;
    folder: string | null;
    name: NameToGet;
  } | null>(null);
  useEffect(() => {
    if (id === null) {
      return;
    }
    const controller = new AbortController();
    requestName(id, folder, controller.signal).then(
      (name) => setFound({ id, folder, name }),
      () => undefined,
    );
    return () => controller.abort();
  }, [id, folder]);
  // Not the one of the folder before.
  return found?.id === id && found.folder === folder ? found.name : null;
}
