import { useEffect, useState } from "react";
import type { PictureToAdd } from "./pictureToAdd";
import { requestName, type NameToGet, type TypedName } from "./savingApi";

const WHILE_TYPING_MS = 250;

/** Ask the server what the picture or its crop would be called in a folder, with what is typed in
 * the form. Null until it told, and when it cannot tell: saving it says why. */
export function useNameToGet(
  { id, language }: Pick<PictureToAdd, "id" | "language">,
  folder: string | null,
  { title, artist, year }: TypedName,
  cropped: boolean,
): NameToGet | null {
  const [found, setFound] = useState<{
    id: string;
    folder: string | null;
    cropped: boolean;
    name: NameToGet;
  } | null>(null);
  const isFirst =
    found?.id !== id || found.folder !== folder || found.cropped !== cropped;
  useEffect(() => {
    if (id === null) {
      return;
    }
    const controller = new AbortController();
    const ask = () =>
      void requestName(
        id,
        folder,
        { title, artist, year },
        cropped,
        language,
        controller.signal,
      ).then(
        (name) => setFound({ id, folder, cropped, name }),
        () => undefined,
      );
    const timer = window.setTimeout(ask, isFirst ? 0 : WHILE_TYPING_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [id, folder, title, artist, year, cropped]);
  if (found === null || found.id !== id) {
    return null;
  }
  // Whether it is taken is only known of the folder that was asked about.
  return isFirst ? { ...found.name, numbered: false } : found.name;
}
