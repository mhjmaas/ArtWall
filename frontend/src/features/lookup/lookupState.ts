/** What is in the lookup: the words, what the sources answered, and what was picked. */

import type { FoundResult } from "@/lib/lookupApi";
import { NO_WORDS, type FilledWords, type WordsInLanguage } from "@/lib/wordsToSearch";

/** What one source has answered to the last search. */
export interface SourceAnswer {
  id: string;
  name: string;
  /** The words that it got in place of those in the field, when it has the title in
   * another language. */
  otherWords: WordsInLanguage | null;
  searching: boolean;
  results: FoundResult[];
  /** Why it could not be searched. */
  problem: Error | null;
  /** It asked to wait, and the problem says how long. */
  busy: boolean;
}

/** What could not be loaded, and why. */
export interface LookupProblem {
  what: "sources" | "considered";
  reason: Error;
}

/** The details that the chosen result still lacks: they are on their way, or why they
 * did not come. */
export type MissingDetails = "loading" | Error;

export interface LookupState {
  open: boolean;
  words: string;
  /** What the words were filled in with. */
  filled: FilledWords;
  /** Every source that is on, in search order. Null until they are known. */
  answers: SourceAnswer[] | null;
  /** The sources themselves are still loading. */
  starting: boolean;
  /** Why there are no answers at all. */
  error: LookupProblem | null;
  /** The user was at the metadata sources after the last search. */
  sourcesVisited: boolean;
  chosen: FoundResult | null;
  missingDetails: MissingDetails | null;
  /** The answers are what the Curator considered, not a search. */
  considered: boolean;
}

export const CLOSED: LookupState = {
  open: false,
  words: "",
  filled: NO_WORDS,
  answers: null,
  starting: false,
  error: null,
  sourcesVisited: false,
  chosen: null,
  missingDetails: null,
  considered: false,
};

/** The sources that were searched with other words than those in the field, by those
 * words, as long as the user leaves the field alone. */
export function searchedOtherwise({
  answers,
  words,
  filled,
}: LookupState): (WordsInLanguage & { sources: string[] })[] {
  const searches = new Map<string, WordsInLanguage & { sources: string[] }>();
  for (const { name, otherWords, problem } of answers ?? []) {
    if (otherWords !== null && !problem && words === filled.words) {
      const before = searches.get(otherWords.words)?.sources ?? [];
      searches.set(otherWords.words, {
        ...otherWords,
        sources: [...before, name],
      });
    }
  }
  return [...searches.values()];
}
