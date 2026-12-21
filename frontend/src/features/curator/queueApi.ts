/** The Curator's queue: how far it is, and starting, pausing, and going on. */

import {
  isFiniteNumber,
  isNullableNumber,
  isNullableString,
  isRecord,
  isStringArray,
  requestValidated,
} from "@/lib/api";
import { isStatus, type CurationStatus } from "@/lib/curation";

const QUEUE = "/api/curator/queue";
export const QUEUE_EVENTS = `${QUEUE}/events`;

const STATES = [
  "no-model",
  "not-started",
  "working",
  "pausing",
  "paused",
  "lost",
  "done",
] as const;
export type QueueState = (typeof STATES)[number];

/** The statuses that the page counts, in its order. */
export const COUNTED = [
  "curated",
  "unable-to-match",
  "checked-by-you",
  "waiting",
] as const;
type Counted = (typeof COUNTED)[number];

/** The address of a work's small picture. */
export const thumbnailOf = (id: string) =>
  `/api/art/thumbnail?id=${encodeURIComponent(id)}`;

/** A work that the Curator curates now. */
export interface BusyWork {
  id: string;
  title: string;
  artist: string | null;
  /** Its latest steps, the last one last. */
  steps: string[];
}

/** A work that the Curator finished lately. */
export interface FinishedWork {
  id: string;
  title: string;
  artist: string | null;
  style: string | null;
  status: CurationStatus;
  notes: string | null;
}

export interface QueueStatus {
  state: QueueState;
  /** The first run was started, so new art joins the queue by itself. */
  started: boolean;
  /** The works of art that it looked at, of those it looked at or is to. */
  done: number;
  of: number;
  counts: Record<Counted, number>;
  /** Art that is not curated and waits for nothing, which the user can add. */
  more: number;
  seconds_a_work: number | null;
  seconds_left: number | null;
  /** When it tries the model again, while the model does not answer. */
  retry_in: number | null;
  busy: BusyWork[];
  /** The latest first. */
  finished: FinishedWork[];
}

function isBusyWork(value: unknown): value is BusyWork {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.title === "string" &&
    isNullableString(value.artist) &&
    isStringArray(value.steps)
  );
}

function isFinishedWork(value: unknown): value is FinishedWork {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.title === "string" &&
    isNullableString(value.artist) &&
    isNullableString(value.style) &&
    isStatus(value.status) &&
    isNullableString(value.notes)
  );
}

export function isQueueStatus(value: unknown): value is QueueStatus {
  if (!isRecord(value) || !isRecord(value.counts)) {
    return false;
  }
  const { counts } = value;
  return (
    STATES.some((state) => state === value.state) &&
    typeof value.started === "boolean" &&
    isFiniteNumber(value.done) &&
    isFiniteNumber(value.of) &&
    COUNTED.every((status) => isFiniteNumber(counts[status])) &&
    isFiniteNumber(value.more) &&
    isNullableNumber(value.seconds_a_work) &&
    isNullableNumber(value.seconds_left) &&
    isNullableNumber(value.retry_in) &&
    Array.isArray(value.busy) &&
    value.busy.every(isBusyWork) &&
    Array.isArray(value.finished) &&
    value.finished.every(isFinishedWork)
  );
}

export type QueueAction = "start" | "pause" | "continue" | "try-again" | "more";

/** Ask the queue to start, pause, go on, try the model again, or curate more. */
export function askQueue(action: QueueAction): Promise<QueueStatus> {
  return requestValidated(
    `${QUEUE}/${action}`,
    { method: "POST" },
    isQueueStatus,
  );
}

/** Read how far the queue is. */
export function requestQueue(signal?: AbortSignal): Promise<QueueStatus> {
  return requestValidated(QUEUE, { signal }, isQueueStatus);
}
