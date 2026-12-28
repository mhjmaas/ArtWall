/** Everything that can filter the wall, with how much of the catalog it holds. */

import {
  isTextByName,
  requestValidated,
  type CollectionOption,
  type NameLanguages,
} from "./api";
import { isFiniteNumber, isRecord, isStringArray } from "./guards";
import { isKind, type Kind } from "./completeArtwork";
import { isStatusFilter, type StatusFilter } from "./curation";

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

/** A tag by its name, or a period by its code. */
export interface NameChoice {
  name: string;
  count: number;
}

/** An artist or a style, or the works without one, which have no name. */
export interface OptionalNameChoice {
  name: string | null;
  count: number;
}

export interface CollectionChoice extends CollectionOption, OptionSummary {}

export interface FilterOptions {
  favorites: OptionSummary;
  /** In the order of the wall, so a folder comes before those inside it. */
  folders: FolderChoice[];
  collections: CollectionChoice[];
  artists: OptionalNameChoice[];
  /** From the earliest period to the latest. */
  years: NameChoice[];
  tags: NameChoice[];
  /** Those that artworks have. */
  styles: OptionalNameChoice[];
  /** Every style of the lists, also those that no artwork has yet, by name. */
  style_choices: string[];
  /** Every tag and collection of the lists, the most used first. */
  tag_choices: string[];
  collection_choices: string[];
  /** Every one of them in order, also without works. */
  kinds: ValueChoice<Kind>[];
  statuses: ValueChoice<StatusFilter>[];
  /** The names that mean an entry of a list without showing, such as those in other
   * languages, each with the one that shows. */
  other_names: Record<"styles" | "tags" | "collections", Record<string, string>>;
  names_in_other_languages: NameLanguages;
}

/** One of a fixed set of values, such as a kind. */
export interface ValueChoice<T extends string> {
  name: T;
  count: number;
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

function isOptionalNameChoices(value: unknown): value is OptionalNameChoice[] {
  return (
    Array.isArray(value) &&
    value.every(
      (choice) =>
        isRecord(choice) &&
        (choice.name === null || typeof choice.name === "string") &&
        isFiniteNumber(choice.count),
    )
  );
}

function isNameChoices(value: unknown): value is NameChoice[] {
  return Array.isArray(value) && value.every(isNameChoice);
}

/** The options as the server tells them, which can have kinds and statuses of a newer
 * Artwall, because a tab stays open during an update. */
type ToldOptions = Omit<FilterOptions, "kinds" | "statuses"> & {
  kinds: NameChoice[];
  statuses: NameChoice[];
};

function knownChoices<T extends string>(
  choices: NameChoice[],
  isValue: (name: unknown) => name is T,
): ValueChoice<T>[] {
  return choices.filter((choice): choice is ValueChoice<T> =>
    isValue(choice.name),
  );
}

function isToldOptions(value: unknown): value is ToldOptions {
  return (
    isRecord(value) &&
    isOptionSummary(value.favorites) &&
    Array.isArray(value.folders) &&
    value.folders.every(isFolderChoice) &&
    Array.isArray(value.collections) &&
    value.collections.every(isCollectionChoice) &&
    isOptionalNameChoices(value.artists) &&
    isNameChoices(value.years) &&
    isNameChoices(value.tags) &&
    isOptionalNameChoices(value.styles) &&
    isStringArray(value.style_choices) &&
    isStringArray(value.tag_choices) &&
    isStringArray(value.collection_choices) &&
    isNameChoices(value.kinds) &&
    isNameChoices(value.statuses) &&
    isRecord(value.other_names) &&
    isTextByName(value.other_names.styles) &&
    isTextByName(value.other_names.tags) &&
    isTextByName(value.other_names.collections) &&
    isTextByName(value.names_in_other_languages)
  );
}

export async function requestFilterOptions(
  options?: RequestInit,
): Promise<FilterOptions> {
  const told = await requestValidated(
    "/api/art/options",
    options,
    isToldOptions,
  );
  return {
    ...told,
    kinds: knownChoices(told.kinds, isKind),
    statuses: knownChoices(told.statuses, isStatusFilter),
  };
}
