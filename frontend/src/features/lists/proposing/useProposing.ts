import { useEffect, useRef, useState } from "react";
import { openEvents } from "@/lib/api";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import type { ListName } from "@/features/lists/api";
import { messages } from "@/features/lists/messages";
import {
  dismissProposal,
  dismissSuggestion,
  isProposingStatus,
  PROPOSING_EVENTS,
  requestWaiting,
  startProposing,
  stopProposing,
  type ProposingStatus,
  type Waiting,
} from "./api";

/** What did not work, by its message. */
type Failed =
  | "notLoaded"
  | "notStarted"
  | "notStopped"
  | "notPutAside"
  | "notDismissed";

const RECONNECT_MS = 3000;

export interface ProposingState {
  /** Null until it has been told. */
  status: ProposingStatus | null;
  /** What waits for the user; null until it has loaded. */
  waiting: Waiting | null;
  /** How the suggestion that this page followed ended. */
  ended: ProposingStatus["ended"];
  /** Why the last request failed, in words. */
  problem: string | null;
  start: () => void;
  stop: () => void;
  /** Go on with the lists as they are, in place of the suggestion. */
  dismiss: () => void;
  /** A suggestion was added to the lists, so that it no longer waits. */
  added: (list: ListName, name: string) => void;
  /** Dismiss a suggestion for good. */
  dismissSuggestion: (list: ListName, name: string) => void;
  /** The suggestion was used, so that it no longer waits. */
  used: () => void;
}

/**
 * Follow the Curator while it suggests lists, and load what it suggested once it
 * is done, and when the page opens.
 */
export function useProposing(): ProposingState {
  const { asking } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [status, setStatus] = useState<ProposingStatus | null>(null);
  const [waiting, setWaiting] = useState<Waiting | null>(null);
  const [problem, setProblem] = useState<{
    failed: Failed;
    reason: Error;
  } | null>(null);
  const [round, setRound] = useState(0);
  const { served } = useLanguage();
  const [followed, setFollowed] = useState(false);
  const runningRef = useRef<boolean | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    requestWaiting(controller.signal).then(setWaiting, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setProblem({ failed: "notLoaded", reason: asError(reason) });
      }
    });
    return () => controller.abort();
  }, [round, served]);

  useEffect(() => {
    let source: EventSource;
    let reconnectTimer: number | undefined;
    const connect = () => {
      source = openEvents(PROPOSING_EVENTS);
      source.onmessage = (event: MessageEvent<string>) => {
        const told: unknown = JSON.parse(event.data);
        if (!isProposingStatus(told)) {
          return;
        }
        // Once it is done, what it suggested waits.
        if (runningRef.current && !told.running) {
          setRound((count) => count + 1);
        }
        runningRef.current = told.running;
        if (told.running) {
          setFollowed(true);
        }
        setStatus(told);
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
      source.close();
    };
  }, []);

  const attempt = (request: () => Promise<unknown>, failed: Failed) => {
    setProblem(null);
    request().catch((reason: unknown) =>
      setProblem({ failed, reason: asError(reason) }),
    );
  };
  const without = (list: ListName, name: string) =>
    setWaiting(
      (latest) =>
        latest && {
          ...latest,
          suggestions: {
            ...latest.suggestions,
            [list]: latest.suggestions[list].filter((one) => one.name !== name),
          },
        },
    );

  return {
    status,
    waiting,
    ended: followed ? (status?.ended ?? null) : null,
    problem: problem && asking[problem.failed](reasonOf(problem.reason, shared)),
    start: () =>
      attempt(async () => {
        // The events tell that it runs, and they may tell that it is done before
        // this answer comes.
        await startProposing();
        setFollowed(true);
      }, "notStarted"),
    stop: () => attempt(stopProposing, "notStopped"),
    dismiss: () =>
      attempt(async () => {
        await dismissProposal();
        setWaiting((latest) => latest && { ...latest, proposal: null });
      }, "notPutAside"),
    added: without,
    dismissSuggestion: (list, name) =>
      attempt(async () => {
        await dismissSuggestion(list, name);
        without(list, name);
      }, "notDismissed"),
    used: () => setWaiting((latest) => latest && { ...latest, proposal: null }),
  };
}
