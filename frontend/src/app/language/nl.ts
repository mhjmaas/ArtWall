import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { counted, number } = dutch;

export const nl: typeof en = {
  names: { curator: "Curator", settings: "Instellingen" },
  wall: "Muur met kunst",
  ledge: {
    logo: "Artwall, terug naar het begin van de muur",
    search: "Kunst zoeken",
    searchWorks: (count) =>
      `Zoek in ${counted(count, { one: "werk", other: "werken" })}`,
    // There is only room for a short word beside the filters.
    addWords: "Zoek…",
    filters: (active) => 
      active > 0 ? `Filters, ${number(active)} aan` : "Filters",
    show: (count) =>
      `Toon ${counted(count, { one: "werk", other: "werken" })}`,
  },
  menu: {
    outOfDate: "De catalogus is misschien niet bijgewerkt",
    toStart: "Terug naar het begin",
    settings: "Mappen, bronnen, Frames en model",
    finishSetup: "Setup afmaken",
  },
  artwork: {
    loading: "Het werk wordt geladen…",
    notLoaded: "De gegevens van dit werk konden niet worden geladen",
    announced: (title, artist, place) =>
      [title, artist ?? "kunstenaar onbekend", place]
        .filter(Boolean)
        .join(", "),
    toWall: "Terug naar de muur",
    wall: "Muur",
  },
  editing: {
    title: "Gegevens bewerken",
    note: "Alleen in Artwall opgeslagen. Je bestand verandert nooit.",
  },
  closed: {
    gone: "Het werk dat je open had, zit niet meer in je kunstmap.",
    unmatched:
      "Het werk dat je open had, past niet meer bij je zoekwoorden en filters.",
  },
  notFound: {
    title: "Dit werk is niet gevonden",
    wrongAddress: "Het adres van dit werk klopt niet.",
  },
  back: {
    toPicture: "Terug naar je afbeelding",
    toWall: "Terug naar de muur",
    toEditing: "Terug naar het bewerken",
    toArtwork: "Terug naar het werk",
  },
};
