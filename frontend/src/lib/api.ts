import { requestAddress } from "./navigation/prefix";
import { inPlainWords, isTold } from "./told";

export interface Artwork {
  id: string;
  sha256: string;
  relative_path: string;
  filename: string;
  folder: string;
  title: string;
  artist: string | null;
  year: number | null;
  tags: string[];
  collections: string[];
  favorite: boolean;
  width: number | null;
  height: number | null;
  orientation: number | null;
  format: string | null;
  file_size: number;
  modified_at: number;
  thumbnail_url: string;
  original_url: string;
}

/** Same-named collections from different sources are different ones. */
export interface CollectionOption {
  source: string;
  name: string;
}

export interface ArtworkPage {
  items: Artwork[];
  total: number;
  /** A number that changes whenever a scan publishes a catalog snapshot. */
  snapshot: number;
}

/** A folder that directly holds artwork. The art root's own is an empty name. */
export interface FolderSection {
  folder: string;
  count: number;
}

/** Every folder section of a catalog snapshot, in the order of the wall. */
export interface FolderSections {
  snapshot: number;
  sections: FolderSection[];
}

/** Where an artwork is in the Active result set of a catalog snapshot. */
export interface ArtworkPlace {
  /** Its present Artwork ID, which a changed file does not keep. Null: it is gone. */
  id: string | null;
  /** Null when it does not match. */
  position: number | null;
  snapshot: number;
}

/** An artwork chosen from the Active result set, and where it is there. */
export interface RandomChoice {
  artwork: Artwork;
  position: number;
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function isNullableNumber(value: unknown): value is number | null {
  return value === null || isFiniteNumber(value);
}

export function isStringArray(value: unknown): value is string[] {
  return (
    Array.isArray(value) &&
    value.every((item: unknown) => typeof item === "string")
  );
}

const STRING_FIELDS = [
  "id",
  "sha256",
  "relative_path",
  "filename",
  "folder",
  "title",
  "thumbnail_url",
  "original_url",
] as const;
const NULLABLE_STRING_FIELDS = ["artist", "format"] as const;
const NULLABLE_NUMBER_FIELDS = [
  "year",
  "width",
  "height",
  "orientation",
] as const;
const NUMBER_FIELDS = ["file_size", "modified_at"] as const;

export function isArtwork(value: unknown): value is Artwork {
  if (!isRecord(value)) {
    return false;
  }

  return (
    STRING_FIELDS.every((field) => typeof value[field] === "string") &&
    NULLABLE_STRING_FIELDS.every(
      (field) => value[field] === null || typeof value[field] === "string",
    ) &&
    NULLABLE_NUMBER_FIELDS.every((field) => isNullableNumber(value[field])) &&
    NUMBER_FIELDS.every((field) => isFiniteNumber(value[field])) &&
    typeof value.favorite === "boolean" &&
    isStringArray(value.tags) &&
    isStringArray(value.collections)
  );
}

function isArtworkPage(value: unknown): value is ArtworkPage {
  if (!isRecord(value) || !Array.isArray(value.items)) {
    return false;
  }

  return (
    value.items.every((item: unknown) => isArtwork(item)) &&
    isFiniteNumber(value.total) &&
    isFiniteNumber(value.snapshot)
  );
}

function isFolderSection(value: unknown): value is FolderSection {
  return (
    isRecord(value) &&
    typeof value.folder === "string" &&
    isFiniteNumber(value.count) &&
    value.count > 0
  );
}

function isFolderSections(value: unknown): value is FolderSections {
  return (
    isRecord(value) &&
    isFiniteNumber(value.snapshot) &&
    Array.isArray(value.sections) &&
    value.sections.every(isFolderSection)
  );
}

function isArtworkPlace(value: unknown): value is ArtworkPlace {
  return (
    isRecord(value) &&
    isNullableString(value.id) &&
    isNullableNumber(value.position) &&
    isFiniteNumber(value.snapshot)
  );
}

function isRandomChoice(value: unknown): value is RandomChoice | null {
  return (
    value === null ||
    (isRecord(value) &&
      isArtwork(value.artwork) &&
      isFiniteNumber(value.position))
  );
}

export function isNullableString(value: unknown): value is string | null {
  return value === null || typeof value === "string";
}

/** A request that the server answered with an error. */
export class RequestError extends Error {
  constructor(
    readonly status: number,
    /** What the server told about it: words, or a list of problems. */
    readonly detail: unknown,
  ) {
    super(`Request failed (${status})`);
  }

  /** Why, in the server's words, if it told. */
  get reason(): string | null {
    return isTold(this.detail) ? inPlainWords(this.detail) : null;
  }
}

/** Read what the server told about each field of a form that it did not accept. */
export function fieldProblems(error: unknown): Partial<Record<string, string>> {
  const problems: Partial<Record<string, string>> = {};
  if (error instanceof RequestError && Array.isArray(error.detail)) {
    for (const problem of error.detail as unknown[]) {
      if (isRecord(problem) && Array.isArray(problem.loc)) {
        const field: unknown = problem.loc.at(-1);
        if (typeof field === "string" && typeof problem.msg === "string") {
          problems[field] = problem.msg;
        }
      }
    }
  }
  return problems;
}

async function failureDetail(response: Response): Promise<unknown> {
  try {
    const payload: unknown = await response.json();
    return isRecord(payload) ? payload.detail : null;
  } catch {
    // Something between here and Artwall may answer with a page of its own.
    return null;
  }
}

export async function requestResponse(
  url: string,
  options?: RequestInit,
): Promise<Response> {
  const response = await fetch(requestAddress(url), options);
  if (!response.ok) {
    throw new RequestError(response.status, await failureDetail(response));
  }
  return response;
}

/** Follow what the server tells as it happens. */
export function openEvents(url: string): EventSource {
  return new EventSource(requestAddress(url));
}

export async function requestValidated<T>(
  url: string,
  options: RequestInit | undefined,
  guard: (value: unknown) => value is T,
): Promise<T> {
  const response = await requestResponse(url, options);
  const payload: unknown = await response.json();
  if (!guard(payload)) {
    throw new Error("Invalid API response");
  }
  return payload;
}

export function requestArtworkPage(
  url: string,
  options?: RequestInit,
): Promise<ArtworkPage> {
  return requestValidated(url, options, isArtworkPage);
}

export function requestFolderSections(
  options?: RequestInit,
): Promise<FolderSections> {
  return requestValidated("/api/art/sections", options, isFolderSections);
}

export function requestArtworkPlace(
  url: string,
  options?: RequestInit,
): Promise<ArtworkPlace> {
  return requestValidated(url, options, isArtworkPlace);
}

/** Null when nothing matches. */
export function requestRandomChoice(
  url: string,
  options?: RequestInit,
): Promise<RandomChoice | null> {
  return requestValidated(url, options, isRandomChoice);
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

/** Why a request failed, in the server's words if it told. */
export function reasonOf(error: unknown): string {
  return (error instanceof RequestError && error.reason) || errorMessage(error);
}
