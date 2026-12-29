/** The Curator's suggestion of the lists: proposing it, following it, and what
 * waits for the user. */

import { requestResponse, requestValidated } from "@/lib/api";
import { isCount, isRecord } from "@/lib/guards";
import { isSteps, type Step } from "@/lib/curatorStep";
import { isTold, type Told } from "@/lib/told";
import { toAddress } from "@/lib/navigation/addressText";
import { isLists, LIST_NAMES, type ListName, type Lists } from "@/features/lists/api";

const WORK = "/api/curator/lists";
const WAITING = "/api/lists";

/** How far the Curator is, and how the last suggestion ended. */
export interface ProposingStatus {
  running: boolean;
  folders_seen: number;
  folders: number;
  works_seen: number;
  /** The art in the folders that it looked into, of all art. */
  percent: number;
  /** Its latest steps, the last one last. */
  steps: Step[];
  ended: { result: string; message: Told } | null;
}

/** A style, tag, or collection that the Curator suggests. */
export interface ProposedEntry {
  name: string;
  /** What the Curator called it first, which stays when it is translated. */
  first_name: string;
  description: string;
  /** Why it suits the art. */
  reason: string;
  /** It is one of the starter lists'. */
  starter: boolean;
  /** The works for which the Curator suggested it while curating. */
  works: number;
  /** The language of the name and the description. A starter entry has its name in that
   * of the proposal. */
  language: string;
  reason_language: string;
}

export type ProposedLists = Record<ListName, ProposedEntry[]>;

/** The complete lists that it suggests, and the starter entries it left out. */
export interface Proposal extends ProposedLists {
  left_out: ProposedLists;
  folders_seen: number;
  folders: number;
  /** The code of the one that it was made in, which its starter entries are in. */
  language: string;
}

export interface Waiting {
  /** The complete lists, until the user uses them or keeps theirs. */
  proposal: Proposal | null;
  /** Entries that later suggestions add, for the user to add or dismiss. */
  suggestions: ProposedLists;
}

/** What using the suggestion changes, in numbers of entries. */
export interface Replacement {
  added: number;
  described: number;
  removed: number;
  kept_used: number;
  kept_yours: number;
}

/** An entry that the user keeps, with what they made of it. */
export interface ChosenEntry {
  name: string;
  description: string;
}

export function isProposingStatus(value: unknown): value is ProposingStatus {
  return (
    isRecord(value) &&
    typeof value.running === "boolean" &&
    isCount(value.folders_seen) &&
    isCount(value.folders) &&
    isCount(value.works_seen) &&
    isCount(value.percent) &&
    isSteps(value.steps) &&
    (value.ended === null ||
      (isRecord(value.ended) &&
        typeof value.ended.result === "string" &&
        isTold(value.ended.message)))
  );
}

function isProposedEntry(value: unknown): value is ProposedEntry {
  return (
    isRecord(value) &&
    typeof value.name === "string" &&
    typeof value.first_name === "string" &&
    typeof value.description === "string" &&
    typeof value.reason === "string" &&
    typeof value.starter === "boolean" &&
    isCount(value.works) &&
    typeof value.language === "string" &&
    typeof value.reason_language === "string"
  );
}

function isProposedLists(value: unknown): value is ProposedLists {
  return (
    isRecord(value) &&
    LIST_NAMES.every((name) => {
      const entries = value[name];
      return Array.isArray(entries) && entries.every(isProposedEntry);
    })
  );
}

function isProposal(value: unknown): value is Proposal {
  return (
    isRecord(value) &&
    isCount(value.folders_seen) &&
    isCount(value.folders) &&
    typeof value.language === "string" &&
    isProposedLists(value.left_out) &&
    isProposedLists(value)
  );
}

function isWaiting(value: unknown): value is Waiting {
  return (
    isRecord(value) &&
    (value.proposal === null || isProposal(value.proposal)) &&
    isProposedLists(value.suggestions)
  );
}

function isReplacement(value: unknown): value is Replacement {
  return (
    isRecord(value) &&
    isCount(value.added) &&
    isCount(value.described) &&
    isCount(value.removed) &&
    isCount(value.kept_used) &&
    isCount(value.kept_yours)
  );
}

const json = (method: string, body?: object): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: body && JSON.stringify(body),
});

/** The address that tells every change of the status as it happens. */
export const PROPOSING_EVENTS = `${WORK}/events`;

export function requestProposingStatus(signal: AbortSignal): Promise<ProposingStatus> {
  return requestValidated(WORK, { signal }, isProposingStatus);
}

export function startProposing(): Promise<ProposingStatus> {
  return requestValidated(WORK, json("POST"), isProposingStatus);
}

export function stopProposing(): Promise<ProposingStatus> {
  return requestValidated(`${WORK}/stop`, json("POST"), isProposingStatus);
}

export function requestWaiting(signal: AbortSignal): Promise<Waiting> {
  return requestValidated(`${WAITING}/proposal`, { signal }, isWaiting);
}

/** What the user keeps, with the language in which the page had the suggestion. It can
 * have been translated since. */
export type ChosenEntries = Record<ListName, ChosenEntry[]> & {
  language: string;
};

/** What using these entries of the suggestion would change. */
export function requestReplacement(chosen: ChosenEntries): Promise<Replacement> {
  return requestValidated(
    `${WAITING}/proposal/changes`,
    json("POST", chosen),
    isReplacement,
  );
}

/** Replace the lists with these entries of the suggestion. */
export function confirmProposal(chosen: ChosenEntries): Promise<Lists> {
  return requestValidated(
    `${WAITING}/proposal/confirm`,
    json("POST", chosen),
    isLists,
  );
}

/** Go on with the lists as they are. */
export async function dismissProposal(): Promise<void> {
  await requestResponse(`${WAITING}/proposal`, json("DELETE"));
}

export function addSuggestion(list: ListName, name: string): Promise<Lists> {
  return requestValidated(
    `${WAITING}/suggestions/${list}`,
    json("POST", { name }),
    isLists,
  );
}

export async function dismissSuggestion(list: ListName, name: string): Promise<void> {
  await requestResponse(
    `${WAITING}/suggestions/${list}?name=${toAddress(name)}`,
    json("DELETE"),
  );
}
