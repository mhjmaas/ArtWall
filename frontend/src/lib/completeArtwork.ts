/** Everything that is stored about one artwork. */

import {
  fieldProblems,
  isArtwork,
  isNullableNumber,
  isNullableString,
  isRecord,
  isStringArray,
  requestValidated,
  type Artwork,
} from "./api";
import { isStatus, type CurationStatus } from "./curation";

export const KINDS = [
  { id: "art", name: "Art" },
  { id: "ai-image", name: "AI image" },
  { id: "other", name: "Other" },
] as const;
export type Kind = (typeof KINDS)[number]["id"];

export const isKind = (value: unknown): value is Kind =>
  KINDS.some(({ id }) => id === value);

/** Where a stored value came from. A source has a name and a link, and so has the
 * Curator for a description that it rewrote from a source's. */
export interface Origin {
  type: "file" | "user" | "source" | "curator";
  name?: string;
  link?: string;
}

const ORIGIN_TYPES = ["file", "user", "source", "curator"];
const SINGLE_FIELDS = [
  "title",
  "artist",
  "year",
  "style",
  "kind",
  "description",
] as const;
const NAME_FIELDS = ["tags", "collections"] as const;

export type SingleField = (typeof SINGLE_FIELDS)[number];
export type NameField = (typeof NAME_FIELDS)[number];
export type DetailField = SingleField | NameField;

/** Null for a field that nobody filled in. Tags and collections go by name. */
export type Origins = Record<SingleField, Origin | null> &
  Record<NameField, Record<string, Origin>>;

/** A result that the Curator considered, without finding it the same work. */
export interface Candidate {
  source: string;
  title: string | null;
  artist: string | null;
  year: number | null;
  link: string | null;
  /** Why it is not the same work, in the Curator's words. */
  why: string;
}

/** One of the identical files of an artwork. */
export interface Place {
  relative_path: string;
  folder: string;
  filename: string;
  /** It was there before, and is kept for when it returns. */
  missing: boolean;
}

/** A single artwork, as returned by the detail, edit, and favorite endpoints. */
export interface CompleteArtwork extends Artwork {
  description: string | null;
  style: string | null;
  /** What it is: what its folder gives it, unless a user chose its own kind. */
  kind: Kind;
  folder_kind: Kind;
  origins: Origins;
  removed_tags: string[];
  removed_collections: string[];
  curation_status: CurationStatus;
  /** Its details come from a match that no picture confirmed. */
  match_not_confirmed: boolean;
  curators_notes: string | null;
  /** What the Curator's latest task on it did, in plain words. */
  curator_steps: string[];
  curator_candidates: Candidate[];
  /** Where its files are, in the order of the wall, and then the missing ones. */
  places: Place[];
}

/** New values. Those that are left out stay, and null clears one. */
export interface DetailChanges {
  title?: string;
  artist?: string | null;
  year?: number | null;
  style?: string | null;
  /** Null lets it follow its folder again. */
  kind?: Kind | null;
  description?: string | null;
  tags?: string[];
  collections?: string[];
}

/** What a picture to add and the name of its file tell about the work. */
export interface ToldDetails {
  title: string | null;
  artist: string | null;
  year: number | null;
  tags: string[];
}

/** What a picture to add says about its kind, below the field. */
export interface KindTold {
  words: string | null;
  /** The words tell what is wrong. */
  wrong: boolean;
  /** Nothing else tells the kind, so the user has to. */
  needed: boolean;
}

function isOrigin(value: unknown): value is Origin {
  return (
    isRecord(value) &&
    ORIGIN_TYPES.some((type) => type === value.type) &&
    (value.name === undefined || typeof value.name === "string") &&
    (value.link === undefined || isWebLink(value.link))
  );
}

function isOrigins(value: unknown): value is Origins {
  return (
    isRecord(value) &&
    SINGLE_FIELDS.every(
      (field) => value[field] === null || isOrigin(value[field]),
    ) &&
    NAME_FIELDS.every((field) => {
      const names = value[field];
      return isRecord(names) && Object.values(names).every(isOrigin);
    })
  );
}

const isWebLink = (value: unknown): value is string | null =>
  value === null || (typeof value === "string" && /^https?:\/\//.test(value));

function isCandidate(value: unknown): value is Candidate {
  return (
    isRecord(value) &&
    typeof value.source === "string" &&
    isNullableString(value.title) &&
    isNullableString(value.artist) &&
    isNullableNumber(value.year) &&
    isWebLink(value.link) &&
    typeof value.why === "string"
  );
}

function isPlace(value: unknown): value is Place {
  return (
    isRecord(value) &&
    typeof value.relative_path === "string" &&
    typeof value.folder === "string" &&
    typeof value.filename === "string" &&
    typeof value.missing === "boolean"
  );
}

export function isCompleteArtwork(value: unknown): value is CompleteArtwork {
  return (
    isRecord(value) &&
    isStatus(value.curation_status) &&
    typeof value.match_not_confirmed === "boolean" &&
    isNullableString(value.curators_notes) &&
    isStringArray(value.curator_steps) &&
    Array.isArray(value.curator_candidates) &&
    value.curator_candidates.every(isCandidate) &&
    Array.isArray(value.places) &&
    value.places.every(isPlace) &&
    isNullableString(value.description) &&
    isNullableString(value.style) &&
    isKind(value.kind) &&
    isKind(value.folder_kind) &&
    isOrigins(value.origins) &&
    isStringArray(value.removed_tags) &&
    isStringArray(value.removed_collections) &&
    isArtwork(value)
  );
}

export function requestArtwork(
  url: string,
  options?: RequestInit,
): Promise<CompleteArtwork> {
  return requestValidated(url, options, isCompleteArtwork);
}

/** What is wrong with the value of each field. */
export type Problems = Partial<Record<DetailField, string>>;

/** Read which fields the server did not accept, and why. */
export function refusedFields(error: unknown): Problems {
  const refused = fieldProblems(error);
  return Object.fromEntries(
    [...SINGLE_FIELDS, ...NAME_FIELDS]
      .filter((field) => refused[field])
      .map((field) => [field, refused[field]]),
  );
}
