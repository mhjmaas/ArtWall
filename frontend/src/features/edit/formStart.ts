/** What a form with details starts from, which does not have to be an artwork. */

import type {
  CompleteArtwork,
  DetailChanges,
  Kind,
  NameField,
  Origin,
  Origins,
  ShownDetail,
  ShownTexts,
  ToldDetails,
} from "@/lib/completeArtwork";
import { NOT_KNOWN } from "@/lib/language/language";

/** A value for every field. */
export type DetailValues = Required<DetailChanges>;

export interface FormStart {
  /** The Artwork ID of the work that it is about, which can be a missing one. Null for a
   * new one. */
  work: string | null;
  /** The kind is null when it goes by the folder. */
  values: DetailValues;
  /** Where each value came from. */
  origins: Origins;
  /** What there is to know about the texts that it starts with, and what shows once one
   * of them is empty. */
  texts: Pick<ShownTexts, "title" | "description">;
  /** Tags and collections that a user took off before. */
  removed: Record<NameField, string[]>;
  /** Not for an artwork, which keeps its only title. Without one, a new one is called
   * after its file. */
  titleMayBeEmpty: boolean;
}

/** Whether the title may be left empty: when another one shows then, or when the work can
 * be called after its file. */
export const mayLackTitle = ({ texts, titleMayBeEmpty }: FormStart): boolean =>
  titleMayBeEmpty || texts.title.next !== null;

/** What is in the form, as it was typed. */
export interface Draft {
  title: string;
  artist: string;
  year: string;
  style: string;
  /** Empty: as its folder. */
  kind: Kind | "";
  description: string;
  tags: string[];
  collections: string[];
  /** Typed, and not yet added to the tags or the collections. */
  newTag: string;
  newCollection: string;
}

/** Start from what is stored about an artwork. */
export function startOf(artwork: CompleteArtwork): FormStart {
  const { title, artist, year, style, description, tags, collections } =
    artwork;
  return {
    work: artwork.id,
    values: {
      title,
      artist,
      year,
      style,
      // Only one that a user chose has an origin.
      kind: artwork.origins.kind ? artwork.kind : null,
      description,
      tags,
      collections,
    },
    origins: artwork.origins,
    texts: artwork.texts,
    removed: {
      tags: artwork.removed_tags,
      collections: artwork.removed_collections,
    },
    titleMayBeEmpty: false,
  };
}

const NOTHING: ToldDetails = {
  title: null,
  artist: null,
  year: null,
  tags: [],
};

/** Start from what is stored about a missing work, whose file is added again. */
export const startOfReturning = (artwork: CompleteArtwork): FormStart => ({
  ...startOf(artwork),
  titleMayBeEmpty: true,
});

/** What is known about a text that a file told, or about none. */
const textOfFile = (text: string | null): ShownDetail => ({
  language: text === null ? null : NOT_KNOWN,
  others: [],
  made_from: null,
  kept: false,
  outdated: false,
  by_language: text === null ? {} : { [NOT_KNOWN]: text },
});

/** Start from what the file of a picture to add tells, which is not known at first. */
export function startOfFile(told: ToldDetails | null): FormStart {
  const { title, artist, year, tags } = told ?? NOTHING;
  const originOf = (value: unknown): Origin | null =>
    value === null ? null : { type: "file" };
  return {
    work: null,
    values: {
      title: title ?? "",
      artist,
      year,
      style: null,
      kind: null,
      description: null,
      tags,
      collections: [],
    },
    origins: {
      title: originOf(title),
      artist: originOf(artist),
      year: originOf(year),
      style: null,
      kind: null,
      description: null,
      tags: Object.fromEntries(tags.map((name) => [name, { type: "file" }])),
      collections: {},
    },
    texts: {
      title: { ...textOfFile(title), next: null },
      description: textOfFile(null),
    },
    removed: { tags: [], collections: [] },
    titleMayBeEmpty: true,
  };
}

export function draftOf({ values }: FormStart): Draft {
  return {
    title: values.title,
    artist: values.artist ?? "",
    year: values.year === null ? "" : String(values.year),
    style: values.style ?? "",
    kind: values.kind ?? "",
    description: values.description ?? "",
    tags: values.tags,
    collections: values.collections,
    newTag: "",
    newCollection: "",
  };
}
