import { useEffect, useState } from "react";
import { requestValidated } from "@/lib/api";
import { isRecord } from "@/lib/guards";
import { isCompleteArtwork, type CompleteArtwork } from "@/lib/completeArtwork";
import { ADDRESS } from "@/features/adding/api";
import type { Language } from "@/lib/language/language";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { patiently } from "@/features/adding/sending/patience";
import { hangs } from "./known";
import { useLongWait, type LongWait } from "./useLongWait";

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

/** Ask which works a picture shows too, as its form has them, until Artwall has looked at
 * all of them. The
 * answer waits a few seconds each time. */
async function requestWorksAlike(
  id: string,
  language: Language,
  signal: AbortSignal,
): Promise<CompleteArtwork[]> {
  const address = `${ADDRESS}/${id}/alike?language=${language}`;
  for (;;) {
    const { works, done } = await patiently(
      () => requestValidated(address, { signal }, isAnswer),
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

interface Alike {
  works: CompleteArtwork[];
  /** How long Artwall is looking for them already. */
  wait: LongWait;
}

/** Return the works on the wall that a picture shows too, in another file, once that is
 * known, and whether that takes long. What comes once it is being saved is not told any
 * more. */
export function useWorksAlike(
  { id, file, known, language }: PictureToAdd,
  saving: boolean,
): Alike {
  const [found, setFound] = useState<{
    file: PictureToAdd["file"];
    works: CompleteArtwork[];
  } | null>(null);
  const [failed, setFailed] = useState<PictureToAdd["file"] | null>(null);
  const isFound = found?.file === file;
  const asks = !isFound && !saving && !hangs(known);
  const wait = useLongWait(id !== null && asks && failed !== file);
  useEffect(() => {
    if (id === null || !asks) {
      return;
    }
    const asking = new AbortController();
    const { signal } = asking;
    requestWorksAlike(id, language, signal).then(
      (works) => {
        if (!signal.aborted) {
          setFound({ file, works });
        }
      },
      // Adding goes on as well without it.
      () => {
        if (!signal.aborted) {
          setFailed(file);
        }
      },
    );
    return () => asking.abort();
  }, [id, file, asks, language]);
  return { works: isFound ? found.works : NONE, wait };
}
