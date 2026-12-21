import { useEffect, useState } from "react";
import { requestSources } from "./sourceApi";

/** Tell how many metadata sources are on, or null until that is known. */
export function useSourcesInUse(): string | null {
  const [note, setNote] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    requestSources(controller.signal).then(
      (sources) => {
        const count = sources.filter(({ enabled }) => enabled).length;
        setNote(count ? `${count} in use` : "None in use");
      },
      // The note is only a hint, and the page itself tells what went wrong.
      () => undefined,
    );
    return () => controller.abort();
  }, []);
  return note;
}
