import { english } from "@/lib/language/writing";

const { dateAndTime, fileSize } = english;

/** Which way a picture is. */
type Shape = "landscape" | "portrait" | "square";

export const en = {
  label: "Artwork label",
  collections: "Collections",
  tags: "Tags",
  edit: "Edit",
  addDetails: "Add details",
  favorite: {
    add: "Favorite",
    added: "Favorited",
    notUpdated: (why: string) =>
      `Favorite could not be updated. ${why}`,
  },
  beside: {
    name: "Artworks beside this one",
    previous: "Previous artwork",
    next: "Next artwork",
    /** For screen readers, while the wall loads before the next artwork can come. */
    waiting: "Waiting for the wall…",
    previousIs: (title: string) => `Previous: ${title}`,
    nextIs: (title: string) => `Next: ${title}`,
  },
  onFrames: (frames: string) => `On ${frames}`,
  originalNotLoaded:
    "The original could not be loaded. It may be too large, unsupported, or corrupt.",
  file: {
    show: "File details",
    hide: "Hide file details",
    places: "Places",
    missing: (path: string) => `${path} (missing)`,
    file: "File",
    folder: "Folder",
    dimensions: "Dimensions",
    size: (width: number, height: number, shape: Shape) =>
      `${width} × ${height}, ${shape}`,
    format: "Format",
    formatAndSize: (format: string | null, bytes: number) =>
      `${format ?? "Unknown"}, ${fileSize(bytes)}`,
    unknown: "Unknown",
    modified: "Modified",
    modifiedAt: (seconds: number) => dateAndTime(seconds),
  },
  deleting: {
    start: "Delete",
    busy: "Deleting…",
    question: (title: string) => `Delete “${title}”?`,
    warning: (paths: string[]) =>
      `This permanently deletes ${paths.join(", ")} and any matching sidecars from the art root, and removes the work and its details from Artwall. This cannot be undone.`,
    keep: "Keep artwork",
  },
};
