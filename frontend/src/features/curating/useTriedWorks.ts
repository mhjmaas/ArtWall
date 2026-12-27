import { useEffect, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { requestWork } from "./api";

export interface TriedWorks {
  /** Null until they have loaded once. */
  works: CompleteArtwork[] | null;
  /** Why some are missing. */
  problem: string | null;
}

/** Load the works that the Curator tries first, and again as it finishes more.
 * Finished is how many works of art it finished. */
export function useTriedWorks(ids: string[], finished: number): TriedWorks {
  const [tried, setTried] = useState<TriedWorks>({ works: null, problem: null });

  useEffect(() => {
    const controller = new AbortController();
    void Promise.allSettled(
      ids.map((id) => requestWork(id, controller.signal)),
    ).then((results) => {
      if (controller.signal.aborted) {
        return;
      }
      const failed = results.find((result) => result.status === "rejected");
      setTried({
        works: results.flatMap((result) =>
          result.status === "fulfilled" ? [result.value] : [],
        ),
        problem: failed
          ? `Some works could not be loaded. ${reasonOf(failed.reason)}`
          : null,
      });
    });
    return () => controller.abort();
  }, [ids, finished]);

  return tried;
}
