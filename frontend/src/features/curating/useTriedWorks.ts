import { useEffect, useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { requestWork } from "./api";
import { messages } from "./messages";

export interface TriedWorks {
  /** Null until they have loaded once. */
  works: CompleteArtwork[] | null;
  /** Why some are missing. */
  problem: string | null;
}

/** Load the works that the Curator tries first, and again as it finishes more.
 * Finished is how many works of art it finished. */
export function useTriedWorks(ids: string[], finished: number): TriedWorks {
  const { tried: words } = useMessages(messages);
  const { served } = useLanguage();
  const shared = useMessages(sharedMessages);
  const [tried, setTried] = useState<{
    works: CompleteArtwork[] | null;
    reason: Error | null;
  }>({ works: null, reason: null });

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
        reason: failed ? asError(failed.reason) : null,
      });
    });
    return () => controller.abort();
  }, [ids, finished, served]);

  const { works, reason } = tried;
  return {
    works,
    problem: reason && words.notLoaded(reasonOf(reason, shared)),
  };
}
