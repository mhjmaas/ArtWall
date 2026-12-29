/** The Curator's model: its settings, the names of models, and testing it; and
 * the Curator's log: whether it is on, the tasks it kept, and one in full. */

import { requestResponse, requestValidated } from "@/lib/api";
import {
  isFiniteNumber,
  isNullableNumber,
  isRecord,
  isStringArray,
} from "@/lib/guards";
import { isKept, isTold, type Kept, type Told } from "@/lib/told";

const ADDRESS = "/api/curator/model";
const LOG_ADDRESS = "/api/curator/log";

export const AT_ONCE = [1, 2, 4, 8] as const;
export type AtOnce = (typeof AT_ONCE)[number];

/** Which setting is wrong. */
export type WrongPart = "address" | "key" | "model";

/** What the model is tried on. */
const LINES = ["answers", "tools", "long", "pictures", "steps"] as const;
export type TestLineId = (typeof LINES)[number];

export interface TestLine {
  id: TestLineId;
  passed: boolean;
  /** What it means, or how long it took, if there is something to say. */
  note: Kept | null;
}

/** How it translated a made-up text into the language that Artwall was in. */
export interface TriedWriting {
  language: string;
  passed: boolean;
  /** What is wrong with it, as far as Artwall can tell. */
  note: Told | null;
  /** In English, or empty when the model was not asked. */
  original: string;
  /** What the model wrote, or empty when it saved nothing. */
  translation: string;
  /** The language that this is in. */
  translation_language: string;
}

export interface ModelTest {
  /** Whether it can do what the Curator cannot do without. */
  ready: boolean;
  problem: WrongPart | null;
  lines: TestLine[];
  /** Null when Artwall was in English, or before it tried this. It only advises. */
  writing: TriedWriting | null;
}

/** The model as it is stored, without its key. */
export interface CuratorModel {
  /** It has an address and a name. */
  connected: boolean;
  address: string;
  model: string;
  has_key: boolean;
  show_pictures: boolean;
  at_once: AtOnce;
  /** The last test of this model. */
  test: ModelTest | null;
  /** The user chose to use it although it missed something. */
  use_anyway: boolean;
}

/** What is sent to store the model. Without a key, the stored one stays. */
export interface ModelSettings {
  address: string;
  model: string;
  /** A new key, or null to remove it. */
  key?: string | null;
  show_pictures: boolean;
  at_once: AtOnce;
}

/** Why an address did not tell which models it has. */
export interface LookupProblem {
  /** The setting that is wrong, when that is known. */
  part: WrongPart | null;
  told: Told;
}

/** The models that an address has. Without a problem it may not list them. */
export interface ModelNames {
  names: string[];
  problem: LookupProblem | null;
}

const isWrongPart = (value: unknown): value is WrongPart | null =>
  value === null || value === "address" || value === "key" || value === "model";

function isTestLine(value: unknown): value is TestLine {
  return (
    isRecord(value) &&
    LINES.some((id) => id === value.id) &&
    typeof value.passed === "boolean" &&
    (value.note === null || isKept(value.note))
  );
}

function isTriedWriting(value: unknown): value is TriedWriting {
  return (
    isRecord(value) &&
    typeof value.language === "string" &&
    typeof value.passed === "boolean" &&
    (value.note === null || isTold(value.note)) &&
    typeof value.original === "string" &&
    typeof value.translation === "string" &&
    typeof value.translation_language === "string"
  );
}

function isModelTest(value: unknown): value is ModelTest {
  return (
    isRecord(value) &&
    typeof value.ready === "boolean" &&
    isWrongPart(value.problem) &&
    Array.isArray(value.lines) &&
    value.lines.every(isTestLine) &&
    (value.writing === null || isTriedWriting(value.writing))
  );
}

function isCuratorModel(value: unknown): value is CuratorModel {
  return (
    isRecord(value) &&
    typeof value.connected === "boolean" &&
    typeof value.address === "string" &&
    typeof value.model === "string" &&
    typeof value.has_key === "boolean" &&
    typeof value.show_pictures === "boolean" &&
    AT_ONCE.some((count) => count === value.at_once) &&
    (value.test === null || isModelTest(value.test)) &&
    typeof value.use_anyway === "boolean"
  );
}

const isLookupProblem = (value: unknown): value is LookupProblem =>
  isRecord(value) &&
  isWrongPart(value.part) &&
  isTold(value.told);

const isModelNames = (value: unknown): value is ModelNames =>
  isRecord(value) &&
  isStringArray(value.names) &&
  (value.problem === null || isLookupProblem(value.problem));

function post<T>(
  address: string,
  guard: (value: unknown) => value is T,
  body?: object,
  signal?: AbortSignal,
): Promise<T> {
  return requestValidated(
    address,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body && JSON.stringify(body),
      signal,
    },
    guard,
  );
}

export function requestModel(signal?: AbortSignal): Promise<CuratorModel> {
  return requestValidated(ADDRESS, { signal }, isCuratorModel);
}

export function saveModel(settings: ModelSettings): Promise<CuratorModel> {
  return requestValidated(
    ADDRESS,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    },
    isCuratorModel,
  );
}

/** Remove the model with its key. */
export async function removeModel(): Promise<void> {
  await requestResponse(ADDRESS, { method: "DELETE" });
}

/** Connect to the address with the stored key, and look up its models. */
export function requestNames(
  address: string,
  signal: AbortSignal,
): Promise<ModelNames> {
  return post(`${ADDRESS}/names`, isModelNames, { address }, signal);
}

/** Try the stored model out with made-up examples. */
export function testModel(): Promise<ModelTest> {
  return post(`${ADDRESS}/test`, isModelTest);
}

/** Use the model although its test found that it misses something. */
export function chooseModelAnyway(): Promise<CuratorModel> {
  return post(`${ADDRESS}/use-anyway`, isCuratorModel);
}

/** A task as the list shows it. */
export interface LoggedTask {
  id: string;
  /** Seconds since 1970, when it started. */
  started_at: number;
  /** The artwork it was about, or what the task is called. */
  title: string;
  result: string;
  seconds: number;
}

/** One step of a task: who did what, how long it took, and what was said. */
export interface LogEntry {
  who: string;
  seconds: number | null;
  text: string;
}

export interface CuratorLog {
  on: boolean;
  /** The latest first. */
  tasks: LoggedTask[];
}

function isLoggedTask(value: unknown): value is LoggedTask {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    isFiniteNumber(value.started_at) &&
    typeof value.title === "string" &&
    typeof value.result === "string" &&
    isFiniteNumber(value.seconds)
  );
}

function isLogEntry(value: unknown): value is LogEntry {
  return (
    isRecord(value) &&
    typeof value.who === "string" &&
    isNullableNumber(value.seconds) &&
    typeof value.text === "string"
  );
}

function isCuratorLog(value: unknown): value is CuratorLog {
  return (
    isRecord(value) &&
    typeof value.on === "boolean" &&
    Array.isArray(value.tasks) &&
    value.tasks.every(isLoggedTask)
  );
}

const isEntries = (value: unknown): value is { entries: LogEntry[] } =>
  isRecord(value) && Array.isArray(value.entries) && value.entries.every(isLogEntry);

export function requestLog(signal?: AbortSignal): Promise<CuratorLog> {
  return requestValidated(LOG_ADDRESS, { signal }, isCuratorLog);
}

/** Switch the log on, or off, which removes what it kept. */
export function switchLog(on: boolean): Promise<CuratorLog> {
  return requestValidated(
    LOG_ADDRESS,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ on }),
    },
    isCuratorLog,
  );
}

/** Return what happened in one task, step by step. */
export async function requestEntries(
  taskId: string,
  signal?: AbortSignal,
): Promise<LogEntry[]> {
  const address = `${LOG_ADDRESS}/${encodeURIComponent(taskId)}`;
  return (await requestValidated(address, { signal }, isEntries)).entries;
}
