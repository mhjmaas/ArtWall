import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { dateAndTime, fileSize } = dutch;

const SHAPES = {
  landscape: "liggend",
  portrait: "staand",
  square: "vierkant",
};

export const nl: typeof en = {
  label: "Bordje bij het werk",
  collections: "Collecties",
  tags: "Tags",
  edit: "Bewerken",
  // Short, because it stands beside the button for the file.
  addDetails: "Aanvullen",
  favorite: {
    add: "Favoriet",
    added: "Favoriet",
    notUpdated: (why) =>
      `De favoriet kon niet worden opgeslagen. ${why}`,
  },
  beside: {
    name: "Werken hiernaast",
    previous: "Vorig werk",
    next: "Volgend werk",
    waiting: "Wacht op de muur…",
    previousIs: (title) => `Vorig werk: ${title}`,
    nextIs: (title) => `Volgend werk: ${title}`,
  },
  onFrames: (frames) => `Op ${frames}`,
  originalNotLoaded:
    "Het origineel kon niet worden geladen. Misschien is het te groot, beschadigd, of van een soort die niet kan worden getoond.",
  file: {
    show: "Over het bestand",
    hide: "Bestand verbergen",
    places: "Plekken",
    missing: (path) => `${path} (ontbreekt)`,
    file: "Bestand",
    folder: "Map",
    dimensions: "Afmetingen",
    size: (width, height, shape) => `${width} × ${height}, ${SHAPES[shape]}`,
    format: "Formaat",
    formatAndSize: (format, bytes) =>
      `${format ?? "Onbekend"}, ${fileSize(bytes)}`,
    unknown: "Onbekend",
    modified: "Gewijzigd",
    modifiedAt: (seconds) => dateAndTime(seconds),
  },
  deleting: {
    start: "Verwijderen",
    busy: "Wordt verwijderd…",
    question: (title) => `“${title}” verwijderen?`,
    warning: (paths) =>
      `Hiermee verdwijnen ${paths.join(", ")} en de sidecars die erbij horen definitief uit je kunstmap, en het werk en de gegevens ervan uit Artwall. Je kunt dit niet ongedaan maken.`,
    keep: "Werk bewaren",
  },
};
