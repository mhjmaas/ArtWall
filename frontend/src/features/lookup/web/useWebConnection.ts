import { useEffect, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, refusedFields, whyOf } from "@/lib/requestErrors";
import { inPlainWords, type Told } from "@/lib/told";
import {
  checkConnection,
  removeConnection,
  type ConnectionCheck,
  type Engine,
  type WebSearch,
} from "./api";

import { messages } from "./messages";

/** After this long without typing, a key or an address is complete. */
const PAUSE_MS = 1_200;
/** After this long, a field was left for something else than the other service or
 * the button that removes what is stored, which both make a check pointless. */
const LEFT_MS = 150;

type Check =
  | { state: "none" }
  | { state: "checking" }
  | { state: Exclude<ConnectionCheck["result"], "accepted" | "unknown"> }
  | { state: "unknown"; reason: string };

/** The same, with what went wrong as it was told. */
type KeptCheck =
  | Exclude<Check, { state: "unknown" }>
  | { state: "unknown"; reason: Told | Error }
  | { state: "not-removed"; reason: Error };

export interface WebConnection {
  /** The service that is shown, which is in use only once it works. */
  engine: Engine;
  choose: (engine: Engine) => void;
  /** What is typed: a key, which is emptied once it is stored, or an address. */
  typed: string;
  check: Check;
  problem: string | undefined;
  change: (typed: string) => void;
  /** The field was left, so what is in it is complete. */
  leave: () => void;
  /** Enter was pressed in it. */
  enter: () => void;
  tryAgain: () => void;
  remove: () => void;
}

/** Check a key or an address as soon as it is there. One that works is stored by
 * that, also when the user has gone on to something else meanwhile. */
export function useWebConnection(
  web: WebSearch | null,
  onChanged: (web: WebSearch) => void,
): WebConnection {
  const { connection: words } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [chosen, setChosen] = useState<Engine | null>(null);
  /** Null until something is typed. Then an address shows as it is stored. */
  const [typed, setTyped] = useState<string | null>(null);
  const [check, setCheck] = useState<KeptCheck>({ state: "none" });
  const [problem, setProblem] = useState<Told>();
  const typedRef = useRef("");
  const checkedRef = useRef<string | null>(null);
  const timerRef = useRef<number | undefined>(undefined);
  /** Counts what the user chose or typed, to know which answer is about it. */
  const turnRef = useRef(0);
  /** The latest check, which stores what works. */
  const runningRef = useRef<Promise<void>>(Promise.resolve());
  /** The check of a field that was left, until it starts. */
  const leftRef = useRef<(() => void) | null>(null);
  useEffect(
    () => () => {
      window.clearTimeout(timerRef.current);
      // The way out was what the field was left for.
      leftRef.current?.();
    },
    [],
  );

  const engine = chosen ?? web?.engine ?? "tavily";

  const begin = (text: string | null) => {
    window.clearTimeout(timerRef.current);
    leftRef.current = null;
    turnRef.current += 1;
    typedRef.current = text?.trim() ?? "";
    checkedRef.current = null;
    setTyped(text);
    setCheck({ state: "none" });
    setProblem(undefined);
  };

  const run = () => {
    window.clearTimeout(timerRef.current);
    leftRef.current = null;
    const asked = typedRef.current;
    if (asked === "" || asked === checkedRef.current) {
      return;
    }
    checkedRef.current = asked;
    setCheck({ state: "checking" });
    const turn = turnRef.current;
    // One after the other, so that the latest one is what stays stored.
    runningRef.current = runningRef.current.then(() =>
      checkTyped(engine, asked, () => turn === turnRef.current),
    );
  };

  const checkTyped = async (
    askedOf: Engine,
    asked: string,
    isCurrent: () => boolean,
  ) => {
    try {
      const { result, message, web_search } = await checkConnection(
        askedOf,
        asked,
      );
      if (result === "accepted") {
        onChanged(web_search);
      }
      if (!isCurrent()) {
        return;
      }
      if (result === "accepted") {
        // The words follow what is stored now.
        begin(null);
      } else {
        setCheck(
          result === "unknown"
            ? { state: "unknown", reason: message ?? "" }
            : { state: result },
        );
      }
    } catch (error: unknown) {
      if (isCurrent()) {
        const refused = refusedFields(error).credential;
        setProblem(refused);
        setCheck(
          refused
            ? { state: "none" }
            : { state: "unknown", reason: asError(error) },
        );
      }
    }
  };

  const shownCheck = (): Check => {
    switch (check.state) {
      case "unknown":
        return { state: "unknown", reason: whyOf(check.reason, shared) };
      case "not-removed":
        return {
          state: "unknown",
          reason: words.notRemoved(whyOf(check.reason, shared)),
        };
      default:
        return check;
    }
  };

  return {
    engine,
    choose: (next) => {
      if (next !== engine) {
        begin(null);
        setChosen(next);
      }
    },
    typed:
      typed ??
      (engine === "searxng" && web?.engine === engine ? web.address : ""),
    check: shownCheck(),
    problem: problem && inPlainWords(problem, shared),
    change: (text) => {
      begin(text);
      if (text.trim() !== "") {
        timerRef.current = window.setTimeout(run, PAUSE_MS);
      }
    },
    leave: () => {
      window.clearTimeout(timerRef.current);
      leftRef.current = run;
      timerRef.current = window.setTimeout(run, LEFT_MS);
    },
    enter: run,
    tryAgain: () => {
      checkedRef.current = null;
      run();
    },
    remove: () => {
      begin(null);
      // Leaving the field for this button starts a check, whose key would otherwise
      // be stored right after this one is removed.
      runningRef.current.then(removeConnection).then(onChanged, (error: unknown) =>
        setCheck({
          state: "not-removed",
          reason: asError(error),
        }),
      );
    },
  };
}
