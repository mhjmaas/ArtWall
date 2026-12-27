/** The user's Frames: what the server knows about them, and changing them. */

import { isArtwork, requestValidated, type Artwork } from "./api";
import {
  isFiniteNumber,
  isNullableNumber,
  isNullableString,
  isRecord,
} from "./guards";
import { reasonOf, RequestError } from "./requestErrors";

const ADDRESS = "/api/frames";

const FRAME_STATES = [
  /** Not asked yet since the server started. */
  "unknown",
  "connected",
  "asleep",
  "silent",
  /** The TV does not accept Artwall any more. */
  "forgotten",
] as const;
export type FrameState = (typeof FRAME_STATES)[number];

/** A connected Frame. */
export interface Frame {
  id: string;
  name: string;
  address: string;
  /** What the TV calls itself. */
  tv_name: string;
  model: string | null;
  state: FrameState;
  /** Sending goes here. */
  favorite: boolean;
  /** How many of the works that Artwall sent stay on it. Null is all. */
  keep: number | null;
  /** How many of them are on it. */
  works: number;
  /** How many of those can be deleted from it: not a favorite on the TV, nor what is
   * on its screen. */
  deletable: number;
  /** The work of the user that it shows, if it shows one. */
  shows: Artwork | null;
  /** That is the one to check the connection with. */
  trying: boolean;
}

export interface Household {
  /** When the server told it, in seconds, to tell newer from older. */
  told_at: number;
  /** In the order that they were added. */
  frames: Frame[];
  /** Which one becomes the favorite when the favorite is removed. */
  next_favorite: string | null;
}

/** The TV at an address. */
export interface FoundTv {
  /** The same: the Frame that the address was entered for. */
  outcome: "new" | "same";
  name: string;
  model: string | null;
}

/** Why a Frame did not do what was asked, in words for the user. */
export interface FrameProblem {
  /** Tells what can be done about it. */
  kind: string;
  title: string;
  advice: string;
}

function isFrame(value: unknown): value is Frame {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.name === "string" &&
    typeof value.address === "string" &&
    typeof value.tv_name === "string" &&
    isNullableString(value.model) &&
    FRAME_STATES.some((state) => state === value.state) &&
    typeof value.favorite === "boolean" &&
    isNullableNumber(value.keep) &&
    isFiniteNumber(value.works) &&
    isFiniteNumber(value.deletable) &&
    (value.shows === null || isArtwork(value.shows)) &&
    typeof value.trying === "boolean"
  );
}

function isHousehold(value: unknown): value is Household {
  return (
    isRecord(value) &&
    isFiniteNumber(value.told_at) &&
    Array.isArray(value.frames) &&
    value.frames.every(isFrame) &&
    isNullableString(value.next_favorite)
  );
}

function isFoundTv(value: unknown): value is FoundTv {
  return (
    isRecord(value) &&
    (value.outcome === "new" || value.outcome === "same") &&
    typeof value.name === "string" &&
    isNullableString(value.model)
  );
}

const isConnected = (
  value: unknown,
): value is Household & { connected: string } =>
  isHousehold(value) &&
  "connected" in value &&
  typeof value.connected === "string";

const isMoved = (value: unknown): value is Household & { found: FoundTv } =>
  isHousehold(value) && "found" in value && isFoundTv(value.found);

/** Read why a request about a Frame failed. */
export function frameProblem(error: unknown): FrameProblem {
  if (error instanceof RequestError && isRecord(error.detail)) {
    const { kind, title, advice } = error.detail;
    if (
      typeof kind === "string" &&
      typeof title === "string" &&
      typeof advice === "string"
    ) {
      return { kind, title, advice };
    }
  }
  return { kind: "failed", title: "That did not work", advice: reasonOf(error) };
}

const withBody = (method: string, body: object, signal?: AbortSignal) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
  signal,
});

const change = (path: string, options: RequestInit) =>
  requestValidated(`${ADDRESS}${path}`, options, isHousehold);

/** What the server knows, without asking a TV. */
export function requestFrames(signal?: AbortSignal): Promise<Household> {
  return requestValidated(ADDRESS, { signal }, isHousehold);
}

/** Have a Frame asked whether it is there and what it shows. */
export function checkFrame(id: string, byUser: boolean): Promise<Household> {
  return change(`/${id}/check?by_user=${byUser}`, { method: "POST" });
}

/** Look whether a new Frame is at an address. */
export function lookForTv(
  address: string,
  signal: AbortSignal,
): Promise<FoundTv> {
  return requestValidated(
    `${ADDRESS}/look`,
    withBody("POST", { address }, signal),
    isFoundTv,
  );
}

/** Look for a Frame at another address, which is kept when it is there. */
export function moveFrame(id: string, address: string, signal: AbortSignal) {
  return requestValidated(
    `${ADDRESS}/${id}/address`,
    withBody("PUT", { address }, signal),
    isMoved,
  );
}

/** Have the TV ask whether Artwall may connect, and wait for the user's answer. */
export function connectFrame(address: string) {
  return requestValidated(ADDRESS, withBody("POST", { address }), isConnected);
}

/** Ask again on a TV that does not accept Artwall any more. */
export function connectFrameAgain(id: string): Promise<Household> {
  return change(`/${id}/connect`, { method: "POST" });
}

/** Stop waiting for the user's answer on a TV. */
export function stopConnecting(address: string): Promise<Household> {
  return change("/stop", withBody("POST", { address }));
}

export function renameFrame(id: string, name: string): Promise<Household> {
  return change(`/${id}/name`, withBody("PUT", { name }));
}

export function keepWorks(
  id: string,
  keep: number | null,
): Promise<Household> {
  return change(`/${id}/keep`, withBody("PUT", { keep }));
}

export function makeFavorite(id: string): Promise<Household> {
  return change(`/${id}/favorite`, { method: "PUT" });
}

/** Show one of the user's works, to check the connection. */
export function showAWork(id: string): Promise<Household> {
  return change(`/${id}/trial`, { method: "PUT" });
}

/** Show what was there before it. */
export function takeWorkOff(id: string): Promise<Household> {
  return change(`/${id}/trial`, { method: "DELETE" });
}

export function removeFrame(
  id: string,
  withWorks: boolean,
): Promise<Household> {
  return change(`/${id}?with_works=${withWorks}`, { method: "DELETE" });
}
