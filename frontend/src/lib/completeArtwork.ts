/** Everything that is stored about one artwork. */

import {
  isArtwork,
  isByParameter,
  isTextByName,
  requestValidated,
  type Artwork,
  type NameLanguages,
} from "./api";
import {
  isNullableNumber,
  isNullableString,
  isRecord,
  isStringArray,
} from "./guards";
import { refusedFields } from "./requestErrors";
import { isKept, isTold, type Kept, type Told } from "./told";
import { isStatus, type CurationStatus } from "./curation";
import type { TextsByLanguage } from "./textsByLanguage";

export const KINDS = ["art", "ai-image", "other"] as const;
export type Kind = (typeof KINDS)[number];

export const isKind = (value: unknown): value is Kind =>
  KINDS.some((kind) => kind === value);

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
  title_language: string;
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

const TEXT_PARTS = ["title", "description", "notes"] as const;
type TextPart = (typeof TEXT_PARTS)[number];

/** What there is to know about the text of a detail that shows. */
export interface ShownText {
  /** The language of the text that shows, "und" when nobody told it, or null without a
   * text. */
  language: string | null;
  /** The other languages that have a text, "und" too. */
  others: string[];
  /** The language that the Curator made it from, by translating it or by keeping it. */
  made_from: string | null;
  kept: boolean;
  /** It is from before what it is about changed. */
  outdated: boolean;
}

/** The same for a detail that a user can fill in. */
export interface ShownDetail extends ShownText {
  /** The texts in the languages of Artwall that are about the work as it is now, and in
   * any case the one that shows. */
  by_language: TextsByLanguage;
}

export interface ShownTitle extends ShownDetail {
  /** The title that shows once a user empties this one, or null when it is the only
   * one. */
  next: { text: string; language: string } | null;
}

/** By what can have a text in each language. */
export interface ShownTexts extends Record<TextPart, ShownText> {
  title: ShownTitle;
  description: ShownDetail;
}

/** What the Curator can translate of an artwork into the language in which it shows. */
export interface ArtworksTranslation {
  /** It lacks a text or a name in that language, but has it in another one. */
  is_missing: boolean;
  /** The user can ask for that: there is a model too. */
  is_offered: boolean;
  /** It was asked for, and the Curator is not done with it. */
  waits: boolean;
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
  names_in_other_languages: NameLanguages;
  /** What filters by the artist, style, tags, and collections, by the parameter and the
   * name, where that is more than the name. */
  filter_values: Record<string, Record<string, string>>;
  texts: ShownTexts;
  translation: ArtworksTranslation;
  curation_status: CurationStatus;
  /** Its details come from a match that no picture confirmed. */
  match_not_confirmed: boolean;
  /** The Curator's own words. */
  curators_notes: string | null;
  /** What Artwall tells below them. */
  artwalls_notes: Told[];
  /** What the Curator's latest task on it did, as codes, or in the words of an earlier Artwall. */
  curator_steps: Kept[];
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
}

export function isOrigin(value: unknown): value is Origin {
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
    typeof value.title_language === "string" &&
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

const isShownText = (value: unknown): value is ShownText =>
  isRecord(value) &&
  isNullableString(value.language) &&
  isStringArray(value.others) &&
  isNullableString(value.made_from) &&
  typeof value.kept === "boolean" &&
  typeof value.outdated === "boolean";

const isNextTitle = (value: unknown): value is ShownTitle["next"] =>
  value === null ||
  (isRecord(value) &&
    typeof value.text === "string" &&
    typeof value.language === "string");

const isTexts = (value: unknown): value is ShownTexts =>
  isRecord(value) &&
  TEXT_PARTS.every((part) => isShownText(value[part])) &&
  isRecord(value.title) &&
  isNextTitle(value.title.next) &&
  isTextByName(value.title.by_language) &&
  isRecord(value.description) &&
  isTextByName(value.description.by_language);

const isTranslation = (value: unknown): value is ArtworksTranslation =>
  isRecord(value) &&
  typeof value.is_missing === "boolean" &&
  typeof value.is_offered === "boolean" &&
  typeof value.waits === "boolean";

export function isCompleteArtwork(value: unknown): value is CompleteArtwork {
  return (
    isRecord(value) &&
    isStatus(value.curation_status) &&
    typeof value.match_not_confirmed === "boolean" &&
    isTranslation(value.translation) &&
    isNullableString(value.curators_notes) &&
    Array.isArray(value.artwalls_notes) &&
    value.artwalls_notes.every(isTold) &&
    Array.isArray(value.curator_steps) &&
    value.curator_steps.every(isKept) &&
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
    isTextByName(value.names_in_other_languages) &&
    isByParameter(value.filter_values) &&
    isTexts(value.texts) &&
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
export type Problems = Partial<Record<DetailField, Told>>;

/** Read which details the server did not accept, and why. */
export function refusedDetails(error: unknown): Problems {
  const refused = refusedFields(error);
  return Object.fromEntries(
    [...SINGLE_FIELDS, ...NAME_FIELDS]
      .filter((field) => refused[field])
      .map((field) => [field, refused[field]]),
  );
}
