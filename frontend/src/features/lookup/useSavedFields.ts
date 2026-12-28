import { useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, refusedFields, whyOf } from "@/lib/requestErrors";
import { inPlainWords, type Told } from "@/lib/told";
import { messages } from "./messages";

/** Texts by the name of their field, for those that have one. */
export type FieldTexts = Record<string, string>;

/** What became of the fields when the user wanted to go. */
export type Settled =
  /** All of it is stored. */
  | "stored"
  /** Something was not accepted just now, or typed meanwhile. */
  | "stopped"
  /** Only what was not accepted before is left. */
  | "standing";

export interface SavedFields {
  /** What is typed, or else what is stored. */
  values: FieldTexts;
  /** Why a field is not stored. */
  problems: Partial<FieldTexts>;
  change: (name: string, value: string) => void;
  /** A field was left for something else, so what is in it is complete. */
  leave: (name: string, next?: string) => void;
  /** Save what was chosen, and not typed. */
  put: (values: FieldTexts) => void;
  /** The number of fields with something that is not stored. */
  unsaved: number;
  /** Leave all of them, and wait until they are stored or refused. */
  settle: () => Promise<Settled>;
  /** Drop what is not stored. */
  reset: () => void;
}

/** What the server says about a field, or why nothing came of saving it. */
type Problem = { refused: Told } | { failed: Told | Error };
type Problems = Partial<Record<string, Problem>>;

interface SavedFieldsOptions {
  /** What the fields are about. For something else, they start over. */
  about: string;
  stored: FieldTexts;
  /** Fields that only work together, so they are saved once all of them were left. */
  together?: string[];
  /** Stores what differs from what is stored by then. Rejects with the problems of the
   * fields, or with another reason. */
  save: (values: FieldTexts) => Promise<unknown>;
}

const only = <Value,>(
  texts: Record<string, Value>,
  keep: (name: string, value: Value) => boolean,
): Record<string, Value> =>
  Object.fromEntries(
    Object.entries(texts).filter(([name, value]) => keep(name, value)),
  );

/**
 * Fields that are saved when they are left, each by itself. One that is not accepted
 * stays as it was typed, with its problem, and does not hold up the others.
 */
export function useSavedFields({
  about,
  stored,
  together = [],
  save,
}: SavedFieldsOptions): SavedFields {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [typed, setTyped] = useState<FieldTexts>({});
  const [problems, setProblems] = useState<Problems>({});
  const [running, setRunning] = useState(0);
  // As they are now, for answers that come before the page shows the last change.
  const nowRef = useRef({ about, typed, problems });
  const runningRef = useRef(new Set<Promise<void>>());

  const keep = (next: {
    typed?: FieldTexts;
    problems?: Problems;
  }) => {
    Object.assign(nowRef.current, next);
    setTyped(nowRef.current.typed);
    setProblems(nowRef.current.problems);
  };
  if (nowRef.current.about !== about) {
    nowRef.current = { about, typed: {}, problems: {} };
    setTyped({});
    setProblems({});
  }

  /** The fields that are saved with this one. */
  const groupOf = (name: string) =>
    together.includes(name) ? together : [name];
  const isStanding = (name: string) =>
    groupOf(name).some((one) => nowRef.current.problems[one] !== undefined);

  const type = (values: FieldTexts) => {
    const names = Object.keys(values).flatMap(groupOf);
    keep({
      typed: { ...nowRef.current.typed, ...values },
      problems: only(
        nowRef.current.problems,
        (name) => !names.includes(name),
      ),
    });
  };

  const storeNow = async (names: string[]) => {
    const now = nowRef.current;
    const left = only(now.typed, (name) => names.includes(name));
    if (Object.keys(left).length === 0) {
      return;
    }
    /** The answer is still about what is in the fields. */
    const isCurrent = () =>
      nowRef.current === now &&
      names.every((name) => now.typed[name] === left[name]);
    try {
      await save(left);
      if (nowRef.current === now) {
        keep({
          // What was typed since stays. The rest shows as it is stored now.
          typed: only(now.typed, (name, value) => value !== left[name]),
          problems: isCurrent()
            ? only(now.problems, (name) => !names.includes(name))
            : now.problems,
        });
      }
    } catch (reason: unknown) {
      if (isCurrent()) {
        keep({ problems: { ...now.problems, ...problemsOf(reason, left) } });
      }
    }
  };

  /** What the server says about the fields, or else why nothing came of it. */
  const problemsOf = (reason: unknown, left: FieldTexts): Problems => {
    const refused = Object.entries(refusedFields(reason)).flatMap(
      ([name, told]) => (told === undefined ? [] : [{ name, told }]),
    );
    const own = refused.filter(({ name }) => name in stored);
    if (own.length > 0) {
      return Object.fromEntries(
        own.map(({ name, told }) => [name, { refused: told }]),
      );
    }
    const failed = refused[0]?.told ?? asError(reason);
    return Object.fromEntries(
      Object.keys(left).map((name) => [name, { failed }]),
    );
  };

  const store = (names: string[]) => {
    const storing = storeNow(names).finally(() => {
      runningRef.current.delete(storing);
      setRunning(runningRef.current.size);
    });
    runningRef.current.add(storing);
    setRunning(runningRef.current.size);
  };

  const settle = async (): Promise<Settled> => {
    const before = nowRef.current.problems;
    const names = Object.keys(nowRef.current.typed);
    for (const group of new Set(names.map(groupOf))) {
      if (!group.some(isStanding)) {
        store(group);
      }
    }
    await Promise.all(runningRef.current);
    const { typed, problems } = nowRef.current;
    if (
      Object.keys(problems).some((name) => before[name] === undefined) ||
      Object.keys(typed).some((name) => !isStanding(name))
    ) {
      return "stopped";
    }
    return Object.keys(problems).length > 0 ? "standing" : "stored";
  };

  const wordsFor = (problem: Problem): string => {
    if ("refused" in problem) {
      return inPlainWords(problem.refused, shared);
    }
    return words.notSaved(whyOf(problem.failed, shared));
  };

  const differs = Object.keys(typed).filter(
    (name) =>
      typed[name]?.trim() !== stored[name] || problems[name] !== undefined,
  );

  return {
    values: { ...stored, ...typed },
    problems: Object.fromEntries(
      Object.entries(problems).flatMap(([name, problem]) =>
        problem ? [[name, wordsFor(problem)]] : [],
      ),
    ),
    change: (name, value) => type({ [name]: value }),
    leave: (name, next) => {
      const group = groupOf(name);
      if (next === undefined || next === name || !group.includes(next)) {
        store(group);
      }
    },
    put: (values) => {
      type(values);
      store(Object.keys(values).flatMap(groupOf));
    },
    // What is on its way may still be refused.
    unsaved: differs.length || (running > 0 ? 1 : 0),
    settle,
    reset: () => keep({ typed: {}, problems: {} }),
  };
}
