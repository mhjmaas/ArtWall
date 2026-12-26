import { useEffect, useState } from "react";
import { isRecord, requestValidated } from "@/lib/api";
import { isCompleteArtwork, type CompleteArtwork } from "@/lib/completeArtwork";
import { ADDRESS } from "@/features/adding/api";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { patiently } from "@/features/adding/sending/patience";
import { hangs } from "./known";

interface Answer {
  works: CompleteArtwork[];
  /** False while Artwall is still looking. */
  done: boolean;
}

function isAnswer(value: unknown): value is Answer {
  return (
    isRecord(value) &&
    typeof value.done === "boolean" &&
    Array.isArray(value.works) &&
    value.works.every(isCompleteArtwork)
  );
}

/** Ask which works a picture shows too, until Artwall has looked at all of them. The
 * answer waits a few seconds each time. */
async function requestWorksAlike(
  id: string,
  signal: AbortSignal,
): Promise<CompleteArtwork[]> {
  for (;;) {
    const { works, done } = await patiently(
      () => requestValidated(`${ADDRESS}/${id}/alike`, { signal }, isAnswer),
      () => undefined,
      signal,
    );
    signal.throwIfAborted();
    if (done) {
      return works;
    }
  }
}

const NONE: CompleteArtwork[] = [];

/** Return the works on the wall that a picture shows too, in another file, once that is
 * known. What comes once it is being saved is not told any more. */
export function useWorksAlike(
  { id, file, known }: PictureToAdd,
  saving: boolean,
): CompleteArtwork[] {
  const [found, setFound] = useState<{
    file: PictureToAdd["file"];
    works: CompleteArtwork[];
  } | null>(null);
  const isFound = found?.file === file;
  const asks = !isFound && !saving && !hangs(known);
  useEffect(() => {
    if (id === null || !asks) {
      return;
    }
    const asking = new AbortController();
    const { signal } = asking;
    requestWorksAlike(id, signal).then(
      (works) => {
        if (!signal.aborted) {
          setFound({ file, works });
        }
      },
      // Adding goes on as well without it.
      () => undefined,
    );
    return () => asking.abort();
  }, [id, file, asks]);
  return isFound ? found.works : NONE;
}
