/** Everything that can filter the wall, with how much of the catalog it holds. */

import {
  isFiniteNumber,
  isRecord,
  requestValidated,
  type CollectionOption,
} from "./api";

/** The thumbnail that stands for an option. */
export interface Cover {
  sha256: string;
  thumbnail_url: string;
}

interface OptionSummary {
  count: number;
  /** Null when there is no artwork to show. */
  cover: Cover | null;
}

/** A folder, counted with everything in the folders inside it. */
export interface FolderChoice {
  folder: string;
  count: number;
}

/** An artist, a period, or a tag. */
export interface NameChoice {
  name: string;
  count: number;
}

export interface CollectionChoice extends CollectionOption, OptionSummary {}

export interface FilterOptions {
  favorites: OptionSummary;
  /** In the order of the wall, so a folder comes before those inside it. */
  folders: FolderChoice[];
  collections: CollectionChoice[];
  artists: NameChoice[];
  /** From the earliest period to the latest. */
  years: NameChoice[];
  tags: NameChoice[];
  /** Every style to choose from, also those that no artwork has yet. */
  styles: NameChoice[];
}

function isCover(value: unknown): value is Cover {
  return (
    isRecord(value) &&
    typeof value.sha256 === "string" &&
    typeof value.thumbnail_url === "string"
  );
}

function isOptionSummary(value: unknown): value is OptionSummary {
  return (
    isRecord(value) &&
    isFiniteNumber(value.count) &&
    (value.cover === null || isCover(value.cover))
  );
}

function isFolderChoice(value: unknown): value is FolderChoice {
  return (
    isRecord(value) &&
    typeof value.folder === "string" &&
    isFiniteNumber(value.count)
  );
}

function isCollectionChoice(value: unknown): value is CollectionChoice {
  return (
    isRecord(value) &&
    typeof value.source === "string" &&
    typeof value.name === "string" &&
    isOptionSummary(value)
  );
}

function isNameChoice(value: unknown): value is NameChoice {
  return (
    isRecord(value) &&
    typeof value.name === "string" &&
    isFiniteNumber(value.count)
  );
}

function isNameChoices(value: unknown): value is NameChoice[] {
  return Array.isArray(value) && value.every(isNameChoice);
}

function isFilterOptions(value: unknown): value is FilterOptions {
  return (
    isRecord(value) &&
    isOptionSummary(value.favorites) &&
    Array.isArray(value.folders) &&
    value.folders.every(isFolderChoice) &&
    Array.isArray(value.collections) &&
    value.collections.every(isCollectionChoice) &&
    isNameChoices(value.artists) &&
    isNameChoices(value.years) &&
    isNameChoices(value.tags) &&
    isNameChoices(value.styles)
  );
}

export function requestFilterOptions(
  options?: RequestInit,
): Promise<FilterOptions> {
  return requestValidated("/api/art/options", options, isFilterOptions);
}
