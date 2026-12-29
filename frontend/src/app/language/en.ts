import { english } from "@/lib/language/writing";

const { counted, number } = english;

/** What the screens say that put the features together. */
export const en = {
  names: { curator: "Curator", settings: "Settings" },
  wall: "Artwork wall",
  ledge: {
    logo: "Artwall, back to the start of the wall",
    search: "Search artwork",
    searchWorks: (count: number) =>
      `Search ${counted(count, { one: "work", other: "works" })}`,
    addWords: "Add words",
    filters: (active: number) =>
      active > 0 ? `Filters, ${number(active)} on` : "Filters",
    show: (count: number) =>
      `Show ${counted(count, { one: "work", other: "works" })}`,
  },
  menu: {
    outOfDate: "The catalog may be out of date",
    toStart: "Back to the start",
    settings: "Folders, sources, Frames and model",
    finishSetup: "Finish setting up",
  },
  artwork: {
    loading: "Loading artwork…",
    notLoaded: "The artwork details could not be loaded",
    /** For screen readers, when another one takes its place. */
    announced: (title: string, artist: string | null, place: string | null) =>
      [title, artist ?? "artist unknown", place].filter(Boolean).join(", "),
    /** The way back, whose word is only seen where there is room. */
    toWall: "Back to wall",
    wall: "Wall",
  },
  /** The form with the details of an artwork. */
  editing: {
    title: "Edit details",
    note: "Saved in Artwall only. Your picture file never changes.",
  },
  /** Why an artwork closed by itself. */
  closed: {
    gone: "The artwork you had open is no longer in your art folder.",
    unmatched:
      "The artwork you had open no longer matches the search and filters.",
  },
  notFound: {
    title: "This artwork could not be found",
    wrongAddress: "This artwork detail URL is invalid.",
  },
  back: {
    toPicture: "Back to your picture",
    toWall: "Back to the wall",
    toEditing: "Back to editing",
    toArtwork: "Back to the artwork",
  },
};
