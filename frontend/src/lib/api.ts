import {
  isFiniteNumber,
  isNullableNumber,
  isNullableString,
  isRecord,
  isStringArray,
} from "./guards";
import { isOtherName, type OtherName } from "./nameMatches";
import type { FilterCalls } from "./nameFilters";
import { requestAddress } from "./navigation/prefix";
import { RequestError } from "./requestErrors";
import { isGroup, type Grouping } from "./wallGroups";

export interface Artwork {
  id: string;
  sha256: string;
  relative_path: string;
  filename: string;
  folder: string;
  title: string;
  /** "und" when nobody told it. */
  title_language: string;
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
  /** How many places the wall has. A work can hang in several. */
  total: number;
  works: number;
  /** A number that changes whenever a scan publishes a catalog snapshot. */
  snapshot: number;
}

/** The languages of styles, tags, and collections by their names, for those that have no
 * name in the language of Artwall. */
export type NameLanguages = Record<string, string>;

/** A section as the server tells it. A folder's name is its path, and that of the
 * art root is empty. */
export interface SectionSummary {
  key: string;
  /** Null when only the key tells what it is, for which sectionName has the words. */
  name: string | null;
  /** That of the name, when it has none in the language of Artwall. */
  language: string | null;
  /** What tells it apart from another section that has the same name. */
  other_name: OtherName | null;
  count: number;
}

/** Every section of a catalog snapshot, in the order of the wall. */
export interface SectionList {
  snapshot: number;
  /** What the sections are. A saved search with folders, opened as the only
   * collection, has those folders. */
  group: Grouping;
  sections: SectionSummary[];
  /** The values of filters that are called something else now, by the parameters of an
   * address, such as { tag: { harbour: "haven" } } once Artwall is in Dutch. */
  renamed: Record<string, Record<string, string>>;
  /** What the values of filters are called that can end in an ID. */
  called: FilterCalls;
}

/** Where an artwork hangs on the wall of a catalog snapshot. */
export interface ArtworkPlace {
  /** Its present Artwork ID, which a changed file does not keep. Null: it is gone. */
  id: string | null;
  /** Null when it does not match, or does not hang in the section asked for. */
  position: number | null;
  /** It is somewhere on the wall, also when not in that section. */
  matches: boolean;
  snapshot: number;
}

/** An artwork chosen from the Active result set, and where it is there. */
export interface RandomChoice {
  artwork: Artwork;
  position: number;
}

const STRING_FIELDS = [
  "id",
  "sha256",
  "relative_path",
  "filename",
  "folder",
  "title",
  "title_language",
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
    isFiniteNumber(value.works) &&
    isFiniteNumber(value.snapshot)
  );
}

function isSectionSummary(value: unknown): value is SectionSummary {
  return (
    isRecord(value) &&
    typeof value.key === "string" &&
    isNullableString(value.name) &&
    isNullableString(value.language) &&
    (value.other_name === null || isOtherName(value.other_name)) &&
    isFiniteNumber(value.count) &&
    value.count > 0
  );
}

export const isTextByName = (value: unknown): value is Record<string, string> =>
  isRecord(value) &&
  Object.values(value).every((one) => typeof one === "string");

/** Texts by the parameters of an address, and by what those have. */
export const isByParameter = (
  value: unknown,
): value is Record<string, Record<string, string>> =>
  isRecord(value) && Object.values(value).every(isTextByName);

function isSectionList(value: unknown): value is SectionList {
  return (
    isRecord(value) &&
    isFiniteNumber(value.snapshot) &&
    isGroup(value.group) &&
    Array.isArray(value.sections) &&
    value.sections.every(isSectionSummary) &&
    isByParameter(value.renamed) &&
    isByParameter(value.called)
  );
}

function isArtworkPlace(value: unknown): value is ArtworkPlace {
  return (
    isRecord(value) &&
    isNullableString(value.id) &&
    isNullableNumber(value.position) &&
    typeof value.matches === "boolean" &&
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

export function requestSections(
  url: string,
  options?: RequestInit,
): Promise<SectionList> {
  return requestValidated(url, options, isSectionList);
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
