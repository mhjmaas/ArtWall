import { useEffect, useRef, useState } from "react";
import { reasonOf, RequestError } from "@/lib/api";
import {
  completeResult,
  requestConsidered,
  searchSource,
  type FoundResult,
} from "@/lib/lookupApi";
import { requestSources } from "@/features/lookup/sources/api";
import { useMediaQuery } from "@/hooks/useMediaQuery";

// Longer than the server takes for a source that answers as slowly as it may.
const TIMEOUT_MS = 45_000;

/** What one source has answered to the last search. */
export interface SourceAnswer {
  id: string;
  name: string;
  searching: boolean;
  results: FoundResult[];
  /** Why it could not be searched. */
  problem: string | null;
  /** It asked to wait, and the problem says how long. */
  busy: boolean;
}

interface LookupState {
  open: boolean;
  words: string;
  /** Every source that is on, in search order. Null until they are known. */
  answers: SourceAnswer[] | null;
  /** The sources themselves are still loading. */
  starting: boolean;
  error: string | null;
  /** The user was at the metadata sources after the last search. */
  sourcesVisited: boolean;
  chosen: FoundResult | null;
  /** What there is to know about its details that are still missing. */
  chosenNote: string | null;
  /** The answers are what the Curator considered, not a search. */
  considered: boolean;
}

const CLOSED: LookupState = {
  open: false,
  words: "",
  answers: null,
  starting: false,
  error: null,
  sourcesVisited: false,
  chosen: null,
  chosenNote: null,
  considered: false,
};

export interface Lookup extends LookupState {
  /** There is room for the artwork, the form, and the results beside each other. The
   * form has its buttons at its own foot then. Otherwise the results take its place,
   * and the buttons are on the ledge. */
  beside: boolean;
  show: (words: string) => void;
  /** Open with the results that the Curator considered for an artwork. */
  showConsidered: (artworkId: string, words: string) => void;
  close: () => void;
  setWords: (words: string) => void;
  search: () => void;
  /** Search with the same words, and ask every source again. */
  searchAgain: () => void;
  choose: (result: FoundResult) => void;
}

/**
 * Search the metadata sources for the artwork in the form. Every source is asked by
 * itself, so that the fast ones show first. Nothing is searched until the user opens
 * the lookup or asks for it there.
 */
export function useLookup(
  editing: boolean,
  atSources: boolean,
  /** Does the change that opens or closes the lookup, maybe a moment later. */
  move: (open: boolean, change: () => void) => void,
): Lookup {
  const [state, setState] = useState(CLOSED);
  const beside = useMediaQuery("(width >= 75rem) and (height >= 40rem)");
  const requestRef = useRef<AbortController | null>(null);
  const editingRef = useRef(editing);
  editingRef.current = editing;
  const update = (changes: Partial<LookupState>) =>
    setState((latest) => ({ ...latest, ...changes }));

  useEffect(() => {
    if (editing) {
      // The next time that the form opens, all of it starts over.
      return () => {
        requestRef.current?.abort();
        setState(CLOSED);
      };
    }
  }, [editing]);

  useEffect(() => {
    if (atSources) {
      return () => update({ sourcesVisited: true });
    }
  }, [atSources]);

  const search = async (words: string, fresh = false) => {
    requestRef.current?.abort();
    const request = new AbortController();
    requestRef.current = request;
    const limited = () =>
      AbortSignal.any([request.signal, AbortSignal.timeout(TIMEOUT_MS)]);
    // What an earlier search still finds must not mix with this one.
    const updateThis = (change: (latest: LookupState) => LookupState) => {
      if (!request.signal.aborted) {
        setState(change);
      }
    };
    const answered = (id: string, answer: Partial<SourceAnswer>) =>
      updateThis((latest) => ({
        ...latest,
        answers:
          latest.answers?.map((one) =>
            one.id === id ? { ...one, ...answer, searching: false } : one,
          ) ?? null,
      }));

    const start = {
      answers: null,
      error: null,
      chosen: null,
      chosenNote: null,
      considered: false,
    };
    if (!words.trim()) {
      update({ ...start, starting: false });
      return;
    }
    update({ ...start, starting: true, sourcesVisited: false });
    let sources;
    try {
      sources = (await requestSources(limited())).filter(
        ({ enabled }) => enabled,
      );
    } catch (error: unknown) {
      const reason = `The sources could not be loaded. ${reasonOf(error)}`;
      updateThis((latest) => ({ ...latest, starting: false, error: reason }));
      return;
    }
    updateThis((latest) => ({
      ...latest,
      starting: false,
      answers: sources.map(({ id, name }) => ({
        id,
        name,
        searching: true,
        results: [],
        problem: null,
        busy: false,
      })),
    }));
    for (const source of sources) {
      searchSource(source, words, fresh, limited()).then(
        (results) => answered(source.id, { results }),
        (error: unknown) =>
          answered(source.id, {
            problem: reasonOf(error),
            busy: error instanceof RequestError && error.status === 503,
          }),
      );
    }
  };

  /** Ask for what the search left out of the result that the user picked. */
  const complete = async (chosen: FoundResult) => {
    const { reference } = chosen;
    const signal = AbortSignal.any([
      requestRef.current?.signal ?? new AbortController().signal,
      AbortSignal.timeout(TIMEOUT_MS),
    ]);
    /** Another one may have been picked since. */
    const about = (latest: LookupState, changes: Partial<LookupState>) =>
      latest.chosen?.reference === reference ? changes : {};
    try {
      const full = await completeResult(chosen, signal);
      setState((latest) => ({
        ...latest,
        ...about(latest, { chosen: full, chosenNote: null }),
        answers:
          latest.answers?.map((answer) => ({
            ...answer,
            results: answer.results.map((one) =>
              one.reference === reference ? full : one,
            ),
          })) ?? null,
      }));
    } catch (error: unknown) {
      const chosenNote = `Its style and description could not be loaded. ${reasonOf(error)}`;
      setState((latest) => ({ ...latest, ...about(latest, { chosenNote }) }));
    }
  };

  const showConsidered = async (artworkId: string, words: string) => {
    requestRef.current?.abort();
    const request = new AbortController();
    requestRef.current = request;
    setState({ ...CLOSED, open: true, words, starting: true, considered: true });
    try {
      const sources = await requestConsidered(
        artworkId,
        AbortSignal.any([request.signal, AbortSignal.timeout(TIMEOUT_MS)]),
      );
      if (!request.signal.aborted) {
        update({
          starting: false,
          answers: sources.map(({ id, name, results }) => ({
            id,
            name,
            results,
            searching: false,
            problem: null,
            busy: false,
          })),
        });
      }
    } catch (error: unknown) {
      if (!request.signal.aborted) {
        update({
          starting: false,
          error: `What the Curator considered could not be loaded. ${reasonOf(error)}`,
        });
      }
    }
  };

  const close = () =>
    move(false, () => {
      if (!beside) {
        // On to the form, which shows what there is to choose from at its top.
        window.scrollTo(0, 0);
      }
      update({ open: false });
    });

  return {
    ...state,
    beside,
    showConsidered: (artworkId, words) => void showConsidered(artworkId, words),
    show: (words) => {
      move(true, () => {
        // The form may have closed first, and must not open with the lookup later.
        if (editingRef.current) {
          update({ open: true });
        }
      });
      // What was typed and found before is still there.
      if (!state.words.trim()) {
        update({ words });
        void search(words);
      }
    },
    close,
    setWords: (words) => update({ words }),
    search: () => void search(state.words),
    searchAgain: () => void search(state.words, true),
    choose: (chosen) => {
      const chosenNote = chosen.has_more
        ? "Loading its style and description…"
        : null;
      if (chosen.has_more) {
        void complete(chosen);
      }
      update({ chosen, chosenNote });
      if (!beside) {
        close();
      }
    },
  };
}
