/** The metadata sources, which only the Artwall server contacts. */

import { isRecord, requestResponse, requestValidated } from "@/lib/api";

const ADDRESS = "/api/sources";

export const DETAILS = [
  { id: "title", name: "Title" },
  { id: "artist", name: "Artist" },
  { id: "year", name: "Year" },
  { id: "style", name: "Style" },
  { id: "description", name: "Description" },
  { id: "tags", name: "Tags" },
  { id: "picture", name: "Picture" },
  { id: "link", name: "Link" },
] as const;
type Detail = (typeof DETAILS)[number]["id"];

const SETTINGS = [
  "name",
  "search_address",
  "results_path",
  "details_address",
] as const;
type Setting = (typeof SETTINGS)[number];

type Texts<Name extends string> = Record<Name, string>;

export interface Source extends Texts<Setting> {
  id: string;
  enabled: boolean;
  /** Where a result has each detail. */
  fields: Texts<Detail>;
  /** The key itself never leaves the server. */
  has_key: boolean;
}

/** What is in the form. */
export interface SourceDraft extends Texts<Setting | Detail> {
  /** A new key. Empty keeps what is stored, unless that is removed. */
  key: string;
  keyRemoved: boolean;
}

export type SourceTextField = Setting | Detail | "key";

function hasTexts<Name extends string>(
  value: unknown,
  names: readonly Name[],
): value is Texts<Name> {
  return (
    isRecord(value) && names.every((name) => typeof value[name] === "string")
  );
}

function isSource(value: unknown): value is Source {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.enabled === "boolean" &&
    typeof value.has_key === "boolean" &&
    hasTexts(
      value.fields,
      DETAILS.map(({ id }) => id),
    ) &&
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

function isTestAnswer(value: unknown): value is { message: string } {
  return isRecord(value) && typeof value.message === "string";
}

const EMPTY_DRAFT: SourceDraft = {
  name: "",
  search_address: "",
  results_path: "",
  details_address: "",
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
  const { name, search_address, results_path, details_address } = source;
  return {
    ...EMPTY_DRAFT,
    ...source.fields,
    name,
    search_address,
    results_path,
    details_address,
  };
}

/** Count what differs from the stored source. */
export function changeCount(source: Source | null, draft: SourceDraft): number {
  const stored = draftOf(source);
  const texts = [...SETTINGS, ...DETAILS.map(({ id }) => id)];
  const changed = texts.filter((name) => draft[name] !== stored[name]);
  return changed.length + (draft.key || draft.keyRemoved ? 1 : 0);
}

function searchSettings(draft: SourceDraft): Record<string, unknown> {
  return {
    search_address: draft.search_address,
    results_path: draft.results_path,
    details_address: draft.details_address,
    fields: Object.fromEntries(DETAILS.map(({ id }) => [id, draft[id]])),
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

/** Store what is in the form, as a new source or in place of one. */
export function saveSource(
  id: string | null,
  draft: SourceDraft,
): Promise<Source> {
  const settings = { ...searchSettings(draft), name: draft.name };
  return id === null
    ? requestValidated(ADDRESS, withBody("POST", settings), isSource)
    : requestValidated(addressOf(id), withBody("PUT", settings), isSource);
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
  id: string | null,
  draft: SourceDraft,
  words: string,
  signal: AbortSignal,
): Promise<string> {
  const { message } = await requestValidated(
    `${ADDRESS}/test`,
    { ...withBody("POST", { ...searchSettings(draft), id, words }), signal },
    isTestAnswer,
  );
  return message;
}
