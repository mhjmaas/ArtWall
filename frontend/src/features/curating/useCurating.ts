import { useEffect, useRef, useState } from "react";
import { openEvents } from "@/lib/api";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import {
  CURATING_EVENTS,
  curatingStatuses,
  startCurating,
  type WorkStatus,
  requestWork,
} from "./api";
import { messages } from "./messages";

const RECONNECT_MS = 3000;

export interface Curating {
  /** How the Curator does with this work; null when it has not this time. */
  status: WorkStatus | null;
  /** Why it could not start. */
  problem: string | null;
  start: () => void;
}

/**
 * Have the Curator curate one artwork now, follow how it goes, and load the
 * artwork again once it is done.
 */
export function useCurating(
  artworkId: string,
  onCurated: (artwork: CompleteArtwork) => void,
): Curating {
  const [statuses, setStatuses] = useState<Record<string, WorkStatus>>({});
  const [followed, setFollowed] = useState<string | null>(null);
  const { notes } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [problem, setProblem] = useState<{ id: string; reason: Error } | null>(
    null,
  );
  const busyRef = useRef<Record<string, boolean>>({});
  const onCuratedRef = useRef(onCurated);
  onCuratedRef.current = onCurated;
  const shownIdRef = useRef(artworkId);
  shownIdRef.current = artworkId;

  useEffect(() => {
    let source: EventSource;
    let reconnectTimer: number | undefined;
    const controller = new AbortController();
    const reload = (curatedId: string) => {
      requestWork(curatedId, controller.signal).then(
        (artwork) => {
          if (shownIdRef.current === curatedId) {
            onCuratedRef.current(artwork);
          }
        },
        // The page loads it again with the next snapshot anyway.
        () => undefined,
      );
    };
    const connect = () => {
      source = openEvents(CURATING_EVENTS);
      source.onmessage = (event: MessageEvent<string>) => {
        let told;
        try {
          told = curatingStatuses(JSON.parse(event.data));
        } catch {
          // Not a status. The next event tells it again.
          return;
        }
        if (!told) {
          return;
        }
        for (const [id, status] of Object.entries(told)) {
          // A work that waits is not done either. A short task can start and end
          // between two events, so that none tells that it runs.
          const busy = status.running || status.waiting;
          const ended = busyRef.current[id] && !busy;
          busyRef.current[id] = busy;
          if (ended && status.ended?.result !== "failed") {
            reload(id);
          }
        }
        setStatuses(told);
      };
      source.onerror = () => {
        if (source.readyState === EventSource.CLOSED) {
          reconnectTimer = window.setTimeout(connect, RECONNECT_MS);
        }
      };
    };
    connect();
    return () => {
      window.clearTimeout(reconnectTimer);
      controller.abort();
      source.close();
    };
  }, []);

  const status = statuses[artworkId] ?? null;
  return {
    // How an earlier task ended is told only on the page that started it.
    status: status && (status.running || followed === artworkId) ? status : null,
    problem:
      problem?.id === artworkId
        ? notes.notStarted(reasonOf(problem.reason, shared))
        : null,
    start: () => {
      setProblem(null);
      setFollowed(artworkId);
      busyRef.current[artworkId] = true;
      // The events tell that it runs, and they may tell that it is done before
      // this answer comes.
      startCurating(artworkId).catch((reason: unknown) =>
        setProblem({ id: artworkId, reason: asError(reason) }),
      );
    },
  };
}
