import { useEffect, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import {
  asError,
  inWords,
  refusedFields,
  whyOf,
} from "@/lib/requestErrors";
import type { Told } from "@/lib/told";
import type { Source } from "@/features/lookup/sources/api";
import { messages } from "@/features/lookup/sources/messages";
import { checkCodes, removeCodes, type Codes } from "@/features/lookup/sources/wikiArtApi";

/** After this long without typing, both keys are complete. WikiArt lets Artwall
 * check only ten times an hour, so not after every letter. */
const PAUSE_MS = 1_200;
const EMPTY: Codes = { access_code: "", secret_code: "" };

type Check =
  | { state: "none" }
  | { state: "checking" }
  | { state: "accepted" }
  | { state: "refused" }
  | { state: "unknown"; reason: string };

/** The same, with what went wrong as it was told. */
type KeptCheck =
  | Exclude<Check, { state: "unknown" }>
  | { state: "unknown"; reason: Told | Error }
  | { state: "not-removed"; reason: Error };

export interface WikiArtKeysState {
  /** What is typed, which is emptied once it is stored. */
  codes: Codes;
  check: Check;
  problems: Partial<Record<string, string>>;
  change: (name: keyof Codes, value: string) => void;
  /** A field was left, so what is in it is complete. */
  leave: () => void;
  tryAgain: () => void;
  remove: () => void;
}

const complete = (codes: Codes) =>
  codes.access_code.trim() !== "" && codes.secret_code.trim() !== "";
const same = (one: Codes, other: Codes | null) =>
  one.access_code === other?.access_code &&
  one.secret_code === other.secret_code;

/** Check the keys of WikiArt as soon as both are there. Those that work are stored
 * by that, also when the user has gone on to something else meanwhile. */
export function useWikiArtKeys(
  onChanged: (wikiArt: Source) => void,
): WikiArtKeysState {
  const words = useMessages(messages).keys;
  const shared = useMessages(sharedMessages);
  const [codes, setCodes] = useState(EMPTY);
  const [check, setCheck] = useState<KeptCheck>({ state: "none" });
  const [problems, setProblems] = useState<Partial<Record<string, Told>>>({});
  const typedRef = useRef(EMPTY);
  const checkedRef = useRef<Codes | null>(null);
  const timerRef = useRef<number | undefined>(undefined);
  /** The latest check, which stores the keys when they work. */
  const runningRef = useRef<Promise<void>>(Promise.resolve());
  const type = (typed: Codes) => {
    typedRef.current = typed;
    setCodes(typed);
  };

  const run = () => {
    const earlier = runningRef.current;
    runningRef.current = Promise.all([earlier, checkTyped()]).then(() => undefined);
  };
  const runRef = useRef(run);
  runRef.current = run;
  // Leaving the keys behind leaves their fields too.
  useEffect(() => () => runRef.current(), []);

  const checkTyped = async () => {
    window.clearTimeout(timerRef.current);
    const asked = typedRef.current;
    if (!complete(asked) || same(asked, checkedRef.current)) {
      return;
    }
    checkedRef.current = asked;
    setCheck({ state: "checking" });
    /** Other keys may have been typed since, which it says nothing about. */
    const current = () => same(asked, typedRef.current);
    try {
      const { result, message, source } = await checkCodes(asked);
      if (result === "accepted") {
        onChanged(source);
      }
      if (!current()) {
        return;
      }
      if (result === "accepted") {
        type(EMPTY);
      }
      setCheck(
        result === "unknown"
          ? { state: "unknown", reason: message ?? "" }
          : { state: result },
      );
    } catch (error: unknown) {
      if (current()) {
        const refused = refusedFields(error);
        const wrong = Object.keys(refused).length > 0;
        setProblems(refused);
        setCheck(
          wrong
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
    codes,
    check: shownCheck(),
    problems: inWords(problems, shared),
    change: (name, value) => {
      window.clearTimeout(timerRef.current);
      const typed = { ...typedRef.current, [name]: value };
      type(typed);
      setCheck({ state: "none" });
      setProblems({});
      checkedRef.current = null;
      if (complete(typed)) {
        timerRef.current = window.setTimeout(run, PAUSE_MS);
      }
    },
    leave: run,
    tryAgain: () => {
      checkedRef.current = null;
      run();
    },
    remove: () => {
      window.clearTimeout(timerRef.current);
      type(EMPTY);
      // Leaving a field for this button starts a check, whose keys would otherwise
      // be stored right after these are removed.
      runningRef.current.then(removeCodes).then(
        (source) => {
          setCheck({ state: "none" });
          onChanged(source);
        },
        (error: unknown) =>
          setCheck({
            state: "not-removed",
            reason: asError(error),
          }),
      );
    },
  };
}
