import { useEffect, useState } from "react";
import { requestSources } from "./sourceApi";

/** Tell the names of the metadata sources that are on, or null until they are
 * known. */
export function useSourcesInUse(): string[] | null {
  const [names, setNames] = useState<string[] | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    requestSources(controller.signal).then(
      (sources) =>
        setNames(
          sources.filter(({ enabled }) => enabled).map(({ name }) => name),
        ),
      // The names are only a hint, and the page itself tells what went wrong.
      () => undefined,
    );
    return () => controller.abort();
  }, []);
  return names;
}
