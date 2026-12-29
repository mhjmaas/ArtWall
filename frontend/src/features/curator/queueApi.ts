/** The Curator's queue: how far it is, and starting, pausing, and going on. */

import { requestValidated } from "@/lib/api";
import {
  isFiniteNumber,
  isNullableNumber,
  isNullableString,
  isRecord,
} from "@/lib/guards";
import { isStatus, type CurationStatus } from "@/lib/curation";
import { isSteps, type Step } from "@/lib/curatorStep";
import { toAddress } from "@/lib/navigation/addressText";
import { filterParameters } from "@/lib/navigation/filterParameters";
import { withPrefix } from "@/lib/navigation/prefix";
import { isTold, type Told } from "@/lib/told";
import { sizedAddress, type ThumbnailSize } from "@/lib/thumbnailSize";
import type { FilterState } from "@/lib/wallState";
import {
  isTranslated,
  isTranslatingNow,
  isUntranslated,
  type Translated,
  type TranslatingNow,
  type Untranslated,
} from "@/features/curator/translating/translatingApi";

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

const TASKS = ["curating", "translating"] as const;
/** What the Curator does with a work. */
export type Task = (typeof TASKS)[number];

/** Tell whether there is a queue that the Curator goes through, also while it
 * stands still. */
export const isUnderWay = (state: QueueState) =>
  ["working", "pausing", "paused", "lost"].includes(state);

/** The statuses that the page counts, in its order. */
export const COUNTED = [
  "curated",
  "unable-to-match",
  "checked-by-you",
  "waiting",
] as const;
type Counted = (typeof COUNTED)[number];

/** The address of a work's picture, which is mostly shown very small. */
export const thumbnailOf = (id: string, size: ThumbnailSize = "small") =>
  withPrefix(sizedAddress(`/api/art/thumbnail?id=${toAddress(id)}`, size));

/** What the Curator does right now. */
export interface Doing {
  told: Told;
  /** How far it is, for what is counted: the pictures that it compares. */
  done: number | null;
  of: number | null;
}

/** A work that the Curator curates now. */
export interface BusyWork {
  id: string;
  title: string;
  title_language: string;
  artist: string | null;
  /** Its latest steps, the last one last. */
  steps: Step[];
  /** Null while the model decides what is next. */
  doing: Doing | null;
  /** For how many whole minutes it is busy with the work. */
  minutes: number;
  /** It is translated, and not curated. */
  is_translation?: true;
}

/** A work that the Curator finished lately. */
export interface FinishedWork {
  id: string;
  title: string;
  title_language: string;
  artist: string | null;
  style: string | null;
  status: CurationStatus;
  /** The Curator's words, and what Artwall tells below them. Of a work that the
   * Curator gave up on, only why. */
  notes: string | null;
  notes_language: string | null;
  artwalls_notes: Told[];
  /** Whether translating it worked. Left out for a work that it curated. */
  is_translated?: boolean;
}

export interface QueueStatus {
  state: QueueState;
  /** Which of the two is told of first, wherever there is only room for one. */
  leads: Task;
  /** Null while nothing waits for a translation. */
  translating: TranslatingNow | null;
  /** The order for translations that is done, or null when the Curator curated since. */
  translated: Translated | null;
  untranslated: Untranslated[];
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
  /** The works that need WikiArt, and when it can be asked again, in seconds
   * since 1970. Null while none has to wait for it. */
  wikiart: { works: number; again_at: number; per_hour: number } | null;
  /** The day on which the web can be searched again, once the searches of the month
   * are used up, such as 2027-01-01. Null while there are some, or it is off. */
  web_spent_until: string | null;
  busy: BusyWork[];
  /** The latest first. */
  finished: FinishedWork[];
}

function isDoing(value: unknown): value is Doing {
  return (
    isRecord(value) &&
    isTold(value.told) &&
    isNullableNumber(value.done) &&
    isNullableNumber(value.of)
  );
}

function isBusyWork(value: unknown): value is BusyWork {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.title === "string" &&
    typeof value.title_language === "string" &&
    isNullableString(value.artist) &&
    isSteps(value.steps) &&
    (value.doing === null || isDoing(value.doing)) &&
    isFiniteNumber(value.minutes) &&
    (value.is_translation === undefined || value.is_translation === true)
  );
}

function isFinishedWork(value: unknown): value is FinishedWork {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.title === "string" &&
    typeof value.title_language === "string" &&
    isNullableString(value.artist) &&
    isNullableString(value.style) &&
    isStatus(value.status) &&
    isNullableString(value.notes) &&
    isNullableString(value.notes_language) &&
    Array.isArray(value.artwalls_notes) &&
    value.artwalls_notes.every(isTold) &&
    (value.is_translated === undefined ||
      typeof value.is_translated === "boolean")
  );
}

export function isQueueStatus(value: unknown): value is QueueStatus {
  if (!isRecord(value) || !isRecord(value.counts)) {
    return false;
  }
  const { counts } = value;
  return (
    STATES.some((state) => state === value.state) &&
    TASKS.some((task) => task === value.leads) &&
    (value.translating === null || isTranslatingNow(value.translating)) &&
    (value.translated === null || isTranslated(value.translated)) &&
    Array.isArray(value.untranslated) &&
    value.untranslated.every(isUntranslated) &&
    typeof value.started === "boolean" &&
    isFiniteNumber(value.done) &&
    isFiniteNumber(value.of) &&
    COUNTED.every((status) => isFiniteNumber(counts[status])) &&
    isFiniteNumber(value.more) &&
    isNullableNumber(value.seconds_a_work) &&
    isNullableNumber(value.seconds_left) &&
    isNullableNumber(value.retry_in) &&
    (value.wikiart === null ||
      (isRecord(value.wikiart) &&
        isFiniteNumber(value.wikiart.works) &&
        isFiniteNumber(value.wikiart.again_at) &&
        isFiniteNumber(value.wikiart.per_hour))) &&
    isNullableString(value.web_spent_until) &&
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

/** The works on the wall that the Curator could curate again. */
export interface Selection {
  works: number;
  /** Of those, the works of art, which alone are curated. */
  art: number;
  /** Of the art, what the user checked. */
  checked: number;
}

function isSelection(value: unknown): value is Selection {
  return (
    isRecord(value) &&
    isFiniteNumber(value.works) &&
    isFiniteNumber(value.art) &&
    isFiniteNumber(value.checked)
  );
}

/** The parts of a work that the Curator can look at again. */
export const PARTS = ["details", "style", "tags", "collections"] as const;
export type Part = (typeof PARTS)[number];

export interface SelectionChoices {
  parts: Part[];
  /** All of it again, or only what is missing. */
  again: boolean;
  /** Also the works that the user checked. */
  checked: boolean;
}

const selectionUrl = (filters: FilterState) => {
  const parameters = filterParameters(filters).toString();
  return `${QUEUE}/selection${parameters ? `?${parameters}` : ""}`;
};

/** Count the works that the search and filters choose, and their art. */
export function requestSelection(
  filters: FilterState,
  signal?: AbortSignal,
): Promise<Selection> {
  return requestValidated(selectionUrl(filters), { signal }, isSelection);
}

/** Queue the art that the search and filters choose now. Return how many works
 * wait for it. */
export async function addSelection(
  filters: FilterState,
  choices: SelectionChoices,
): Promise<number> {
  const answer = await requestValidated(
    selectionUrl(filters),
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(choices),
    },
    (value: unknown): value is { added: number } =>
      isRecord(value) && isFiniteNumber(value.added),
  );
  return answer.added;
}

/** The notes on a finished work, for where they are one text. */
export const notesOf = (work: FinishedWork) => ({
  curators: work.notes,
  language: work.notes_language,
  artwalls: work.artwalls_notes,
});
