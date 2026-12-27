import { useEffect, useRef, useState } from "react";
import { openEvents } from "@/lib/api";
import { reasonOf } from "@/lib/requestErrors";
import type { ListName } from "./api";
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
} from "./proposalApi";

const RECONNECT_MS = 3000;

export interface ProposingState {
  /** Null until it has been told. */
  status: ProposingStatus | null;
  /** What waits for the user; null until it has loaded. */
  waiting: Waiting | null;
  /** How the suggestion that this page followed ended. */
  ended: ProposingStatus["ended"];
  /** Why the last request failed. */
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
  const [status, setStatus] = useState<ProposingStatus | null>(null);
  const [waiting, setWaiting] = useState<Waiting | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [round, setRound] = useState(0);
  const [followed, setFollowed] = useState(false);
  const runningRef = useRef<boolean | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    requestWaiting(controller.signal).then(setWaiting, (reason: unknown) => {
      if (!controller.signal.aborted) {
        setProblem(
          `What the Curator suggested could not be loaded. ${reasonOf(reason)}`,
        );
      }
    });
    return () => controller.abort();
  }, [round]);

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

  const attempt = (request: () => Promise<unknown>, failed: string) => {
    setProblem(null);
    request().catch((reason: unknown) => setProblem(`${failed} ${reasonOf(reason)}`));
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
    problem,
    start: () =>
      attempt(async () => {
        // The events tell that it runs, and they may tell that it is done before
        // this answer comes.
        await startProposing();
        setFollowed(true);
      }, "The Curator could not start."),
    stop: () => attempt(stopProposing, "The Curator could not be stopped."),
    dismiss: () =>
      attempt(async () => {
        await dismissProposal();
        setWaiting((latest) => latest && { ...latest, proposal: null });
      }, "The suggestion could not be put aside."),
    added: without,
    dismissSuggestion: (list, name) =>
      attempt(async () => {
        await dismissSuggestion(list, name);
        without(list, name);
      }, "The suggestion could not be dismissed."),
    used: () => setWaiting((latest) => latest && { ...latest, proposal: null }),
  };
}
