import { useEffect, useRef, useState } from "react";
import { messages as addingMessages } from "@/features/adding/language/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, RequestError } from "@/lib/requestErrors";
import { folderName } from "@/lib/folderPaths";
import { inPlainWords } from "@/lib/told";
import {
  requestNamedFolder,
  type FolderToChoose,
  type NamedFolder,
} from "@/features/adding/savingApi";
import {
  savingProblemOf,
  savingProblemWords,
} from "@/features/adding/savingProblems";
import { messages, type FolderWords } from "./messages";

const WHILE_TYPING_MS = 250;

interface Typed {
  /** The folder that the new one goes in. */
  parent: string;
  name: string;
}

/** What the server made of a name, or why it could not tell. */
interface Told {
  about: Typed;
  named: NamedFolder | null;
  error: Error | null;
}

export interface NewFolder {
  /** The name as it is typed, or null while no folder is made. */
  name: string | null;
  words: string;
  /** The words tell why the name cannot be used. */
  wrong: boolean;
  /** There is a name that may be used. */
  isUsable: boolean;
  start: () => void;
  type: (name: string) => void;
  stop: () => void;
  /** Return the folder that the name leads to, or null when there is none or when the user
   * went on meanwhile. */
  take: () => Promise<FolderToChoose | null>;
}

const isSame = (one: Typed | null, other: Typed | null) =>
  one?.parent === other?.parent && one?.name === other?.name;

async function ask(about: Typed, signal?: AbortSignal): Promise<Told> {
  try {
    const named = await requestNamedFolder(about.parent, about.name, signal);
    return { about, named, error: null };
  } catch (error: unknown) {
    return { about, named: null, error: asError(error) };
  }
}

/** What the name becomes, once nothing is wrong with it. */
function wordsAbout(
  { parent, name }: Typed,
  named: NamedFolder | null,
  words: FolderWords["new"],
): string {
  if (named && !named.folder?.isNew) {
    return words.isThere(named.name);
  }
  if (named && named.name !== name.trim().normalize("NFC")) {
    return words.called(named.name);
  }
  return words.in(folderName(parent));
}

/** Naming a new folder in another one. It is only made once the picture is added, and the
 * server tells what the name becomes. */
export function useNewFolder(parent: string): NewFolder {
  const shared = useMessages(sharedMessages);
  const adding = useMessages(addingMessages);
  const words = useMessages(messages).new;
  const [name, setName] = useState<string | null>(null);
  const [lastTold, setTold] = useState<Told | null>(null);
  const isBlank = !name?.trim();
  const typed = name === null ? null : { parent, name };
  const typedRef = useRef(typed);
  typedRef.current = typed;
  // Of the name before the last letter, until there is an answer about this one.
  const told = !isBlank && lastTold?.about.parent === parent ? lastTold : null;
  const isCurrent = told !== null && isSame(told.about, typed);

  useEffect(() => {
    if (name === null || isBlank) {
      setTold(null);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void ask({ parent, name }, controller.signal).then((next) => {
        if (!controller.signal.aborted) {
          setTold(next);
        }
      });
    }, WHILE_TYPING_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [parent, name]);
  useEffect(
    () => () => {
      typedRef.current = null;
    },
    [],
  );

  const problem = told?.named?.problem ?? null;
  let wrong: string | null = null;
  if (told?.error) {
    wrong =
      told.error instanceof RequestError
        ? savingProblemWords(savingProblemOf(told.error), adding, shared)
        : adding.noAnswer;
  } else if (problem) {
    wrong = inPlainWords(problem, shared);
  }

  return {
    name,
    words:
      wrong ??
      wordsAbout(
        told?.about ?? { parent, name: "" },
        told?.named ?? null,
        words,
      ),
    wrong: wrong !== null,
    isUsable: !isBlank && !(isCurrent && told.named?.problem),
    start: () => setName(""),
    type: setName,
    stop: () => setName(null),
    take: async () => {
      if (!typed || isBlank) {
        return null;
      }
      const answer = isCurrent && told.named ? told : await ask(typed);
      if (!isSame(typedRef.current, typed)) {
        return null;
      }
      setTold(answer);
      return answer.named?.folder ?? null;
    },
  };
}
