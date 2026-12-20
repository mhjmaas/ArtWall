/** Everything that is stored about one artwork, and saving what a user changed. */

import {
  fieldProblems,
  isArtwork,
  isNullableString,
  isRecord,
  isStringArray,
  requestValidated,
  type Artwork,
} from "./api";
import type { FoundReferences } from "./foundValues";

export const KINDS = [
  { id: "art", name: "Art" },
  { id: "ai-image", name: "AI image" },
  { id: "other", name: "Other" },
] as const;
export type Kind = (typeof KINDS)[number]["id"];

/** Where a stored value came from. Only a source has a name and a link. */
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

/** A single artwork, as returned by the detail, edit, and favorite endpoints. */
export interface CompleteArtwork extends Artwork {
  description: string | null;
  style: string | null;
  kind: Kind;
  origins: Origins;
  removed_tags: string[];
  removed_collections: string[];
}

/** New values. Those that are left out stay, and null clears one. */
export interface DetailChanges {
  title?: string;
  artist?: string | null;
  year?: number | null;
  style?: string | null;
  kind?: Kind;
  description?: string | null;
  tags?: string[];
  collections?: string[];
}

function isOrigin(value: unknown): value is Origin {
  return (
    isRecord(value) &&
    ORIGIN_TYPES.some((type) => type === value.type) &&
    (value.name === undefined || typeof value.name === "string") &&
    (value.link === undefined || typeof value.link === "string")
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

function isCompleteArtwork(value: unknown): value is CompleteArtwork {
  return (
    isRecord(value) &&
    isNullableString(value.description) &&
    isNullableString(value.style) &&
    KINDS.some(({ id }) => id === value.kind) &&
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

export function saveDetails(
  artworkId: string,
  changes: DetailChanges,
  found: FoundReferences,
  signal: AbortSignal,
): Promise<CompleteArtwork> {
  return requestArtwork(`/api/art/${encodeURIComponent(artworkId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...changes, found }),
    signal,
  });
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
