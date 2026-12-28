/** The metadata sources, which only the Artwall server contacts. */

import { requestResponse, requestValidated } from "@/lib/api";
import { isRecord, isStringArray } from "@/lib/guards";
import { isTold, type Told } from "@/lib/told";

const ADDRESS = "/api/sources";

export const WIKIPEDIA_ID = "wikipedia";
export const RIJKSMUSEUM_ID = "rijksmuseum";

/** What a result can have, in the order of the form. */
export const DETAILS = [
  "title",
  "artist",
  "year",
  "style",
  "description",
  "tags",
  "picture",
  "link",
] as const;
export type Detail = (typeof DETAILS)[number];

const SETTINGS = [
  "name",
  "search_address",
  "results_path",
  "details_address",
  "header_name",
  "header_value",
] as const;
type Setting = (typeof SETTINGS)[number];

/** How many requests a source takes, as the form has them. */
const LIMITS = ["per_minute", "at_once", "per_hour"] as const;
type Limit = (typeof LIMITS)[number];

/** What is saved by leaving it, and not with how Artwall reads the source. */
export const LEFT_SETTINGS = [...LIMITS, "header_name", "header_value"] as const;

/** As many at the same time as a source may take. */
export const AT_ONCE_CHOICES = ["1", "2", "3"];

type Texts<Name extends string> = Record<Name, string>;

export interface Source extends Texts<Setting> {
  id: string;
  enabled: boolean;
  /** Artwall knows how to search it, so only its limits can be set. */
  built_in: boolean;
  /** Where a result has each detail. */
  fields: Texts<Detail>;
  /** The key itself never leaves the server. */
  has_key: boolean;
  per_minute: number;
  at_once: number;
  /** Null for a source that does not count the hour, which is all but WikiArt. */
  per_hour: number | null;
  /** What the source allows, which "Restore the defaults" puts back. */
  default_per_minute: number;
  default_at_once: number;
  default_per_hour: number | null;
  /** The same, for the user. */
  limits_note: Told;
  /** Artwall knows what this source asks, so it has no extra header to set. */
  known: boolean;
  /** Its requests carry the contact address. */
  receives_contact: boolean;
  /** The languages that it has titles in. Null for one that has any, or of which Artwall
   * does not know it. */
  languages: string[] | null;
}

/** The settings of a source, as a form has them. */
export interface SourceDraft extends Texts<Setting | Detail | Limit> {
  /** A new key. Empty keeps what is stored, unless that is removed. */
  key: string;
  keyRemoved: boolean;
}

/** What tells how Artwall reads a source, which is saved together. */
export type ReadingField =
  | Exclude<Setting, "header_name" | "header_value">
  | Detail
  | "key";

function hasTexts<Name extends string>(
  value: unknown,
  names: readonly Name[],
): value is Texts<Name> {
  return (
    isRecord(value) && names.every((name) => typeof value[name] === "string")
  );
}

const isCount = (value: unknown): value is number =>
  typeof value === "number" && Number.isInteger(value) && value > 0;

export function isSource(value: unknown): value is Source {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.enabled === "boolean" &&
    typeof value.built_in === "boolean" &&
    typeof value.has_key === "boolean" &&
    [
      value.per_minute,
      value.at_once,
      value.default_per_minute,
      value.default_at_once,
    ].every(isCount) &&
    [value.per_hour, value.default_per_hour].every(
      (limit) => limit === null || isCount(limit),
    ) &&
    isTold(value.limits_note) &&
    typeof value.known === "boolean" &&
    typeof value.receives_contact === "boolean" &&
    (value.languages === null || isStringArray(value.languages)) &&
    hasTexts(value.fields, DETAILS) &&
    hasTexts(value, SETTINGS)
  );
}

function isSourceList(value: unknown): value is { sources: Source[] } {
  return (
    isRecord(value) &&
    Array.isArray(value.sources) &&
    value.sources.every(isSource)
  );
}

function isTestAnswer(value: unknown): value is { message: Told } {
  return isRecord(value) && isTold(value.message);
}

const EMPTY_DRAFT: SourceDraft = {
  name: "",
  search_address: "",
  results_path: "",
  details_address: "",
  header_name: "",
  header_value: "",
  per_minute: "60",
  at_once: "1",
  per_hour: "",
  title: "",
  artist: "",
  year: "",
  style: "",
  description: "",
  tags: "",
  picture: "",
  link: "",
  key: "",
  keyRemoved: false,
};

/** Fill the form with a source, or leave it empty for a new one. */
export function draftOf(source: Source | null): SourceDraft {
  if (!source) {
    return EMPTY_DRAFT;
  }
  return {
    ...EMPTY_DRAFT,
    ...source.fields,
    ...Object.fromEntries(SETTINGS.map((name) => [name, source[name]])),
    per_minute: String(source.per_minute),
    at_once: String(source.at_once),
    per_hour: String(source.per_hour ?? ""),
  };
}

/** The limits of what the source allows. */
export function defaultLimits(source: Source): Pick<SourceDraft, Limit> {
  return {
    per_minute: String(source.default_per_minute),
    at_once: String(source.default_at_once),
    per_hour: String(source.default_per_hour ?? ""),
  };
}

/** Count what differs from the stored source. */
export function changeCount(source: Source | null, draft: SourceDraft): number {
  const stored = draftOf(source);
  const texts = [...SETTINGS, ...DETAILS];
  const changed = texts.filter((name) => draft[name] !== stored[name]);
  return changed.length + (draft.key || draft.keyRemoved ? 1 : 0);
}

/** What can be set of a source that is built in. */
function limitSettings(
  source: Source | null,
  draft: SourceDraft,
): Partial<Record<Limit, string>> {
  const { per_minute, at_once, per_hour } = draft;
  // The server tells what is not a number.
  return {
    per_minute,
    at_once,
    ...(source?.per_hour ? { per_hour } : {}),
  };
}

function searchSettings(
  source: Source | null,
  draft: SourceDraft,
): Record<string, unknown> {
  return {
    search_address: draft.search_address,
    results_path: draft.results_path,
    details_address: draft.details_address,
    header_name: draft.header_name,
    header_value: draft.header_value,
    ...limitSettings(source, draft),
    fields: Object.fromEntries(DETAILS.map((detail) => [detail, draft[detail]])),
    // Left out, the stored one stays.
    ...(draft.key
      ? { key: draft.key }
      : draft.keyRemoved
        ? { key: null }
        : {}),
  };
}

const withBody = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

const addressOf = (id: string) => `${ADDRESS}/${encodeURIComponent(id)}`;

export async function requestSources(signal: AbortSignal): Promise<Source[]> {
  const { sources } = await requestValidated(ADDRESS, { signal }, isSourceList);
  return sources;
}

/** What is in the form, as far as the source can have it. */
const settingsOf = (source: Source | null, draft: SourceDraft) =>
  source?.built_in
    ? limitSettings(source, draft)
    : searchSettings(source, draft);

/** Store what is in the form, as a new source or in place of one. */
export function saveSource(
  source: Source | null,
  draft: SourceDraft,
): Promise<Source> {
  const settings = source?.built_in
    ? limitSettings(source, draft)
    : { ...searchSettings(source, draft), name: draft.name };
  return source === null
    ? requestValidated(ADDRESS, withBody("POST", settings), isSource)
    : requestValidated(addressOf(source.id), withBody("PUT", settings), isSource);
}

export function switchSource(id: string, enabled: boolean): Promise<Source> {
  return requestValidated(
    `${addressOf(id)}/enabled`,
    withBody("PUT", { enabled }),
    isSource,
  );
}

export async function removeSource(id: string): Promise<void> {
  await requestResponse(addressOf(id), { method: "DELETE" });
}

/** Run one real search with what is in the form, and return what came of it. */
export async function testSource(
  source: Source | null,
  draft: SourceDraft,
  words: string,
  signal: AbortSignal,
): Promise<Told> {
  const id = source?.id ?? null;
  const settings = settingsOf(source, draft);
  const { message } = await requestValidated(
    `${ADDRESS}/test`,
    { ...withBody("POST", { ...settings, id, words }), signal },
    isTestAnswer,
  );
  return message;
}
