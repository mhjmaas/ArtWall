/** What the screens say that put the features together. */
export const en = {
  names: { curator: "Curator", settings: "Settings" },
  wall: "Artwork wall",
  ledge: {
    logo: "Artwall, back to the start of the wall",
    search: "Search artwork",
    searchWorks: (works: string) => `Search ${works}`,
    addWords: "Add words",
    filters: (active: number) =>
      active > 0 ? `Filters, ${active} on` : "Filters",
    show: (works: string) => `Show ${works}`,
  },
  menu: {
    outOfDate: "The catalog may be out of date",
    toStart: "Back to the start",
    settings: "Folders, sources, Frames and model",
    finishSetup: "Finish setting up",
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
