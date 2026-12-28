/** What is in the lookup: the words, what the sources answered, and what was picked. */

import type { FoundResult } from "@/lib/lookupApi";

/** What one source has answered to the last search. */
export interface SourceAnswer {
  id: string;
  name: string;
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
  answers: null,
  starting: false,
  error: null,
  sourcesVisited: false,
  chosen: null,
  missingDetails: null,
  considered: false,
};
