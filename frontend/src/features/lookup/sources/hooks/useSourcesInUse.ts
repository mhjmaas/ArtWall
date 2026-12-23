import { useEffect, useState } from "react";
import { requestSources } from "@/features/lookup/sources/api";
import { requestWebSearch } from "@/features/lookup/web/api";

export interface SourcesInUse {
  /** The names of the metadata sources that are on. */
  names: string[];
  /** The Curator can search the web as well. */
  web: boolean;
}

/** Tell what is on, or null until that is known. */
export function useSourcesInUse(): SourcesInUse | null {
  const [inUse, setInUse] = useState<SourcesInUse | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const webIsOn = requestWebSearch(signal).then(
      ({ enabled }) => enabled,
      () => false,
    );
    Promise.all([requestSources(signal), webIsOn]).then(
      ([sources, web]) => {
        if (!signal.aborted) {
          const on = sources.filter(({ enabled }) => enabled);
          setInUse({ names: on.map(({ name }) => name), web });
        }
      },
      // It is only a hint, and the page itself tells what went wrong.
      () => undefined,
    );
    return () => controller.abort();
  }, []);
  return inUse;
}
