/** What a form with details starts from, which does not have to be an artwork. */

import type {
  CompleteArtwork,
  DetailChanges,
  Kind,
  NameField,
  Origins,
} from "@/lib/completeArtwork";

/** A value for every field. */
export type DetailValues = Required<DetailChanges>;

export interface FormStart {
  /** The kind is null when it goes by the folder. */
  values: DetailValues;
  /** Where each value came from. */
  origins: Origins;
  /** Tags and collections that a user took off before. */
  removed: Record<NameField, string[]>;
  /** Not for an artwork. Without a title, a new one is called after its file. */
  titleMayBeEmpty: boolean;
}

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
  const { title, artist, year, style, description, tags, collections } = artwork;
  return {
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
    removed: {
      tags: artwork.removed_tags,
      collections: artwork.removed_collections,
    },
    titleMayBeEmpty: false,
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
