import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { ago, all, counted, plural } = dutch;

const capitalized = (words: string) =>
  words.charAt(0).toUpperCase() + words.slice(1);

export const nl: typeof en = {
  work: (title, artist, frames) =>
    [title, artist ?? "kunstenaar onbekend", frames && `op ${frames}`]
      .filter(Boolean)
      .join(", "),
  workLoading: "Werk wordt geladen",
  onFrame: (name, title) => `Op ${name}: ${title}. Openen`,
  steps: { closer: "Dichterbij", back: "Verder weg" },
  map: {
    name: "Plek langs de muur",
    place: (position, section) => `${position}, ${section}`,
  },
  menu: "Menu",
  groups: {
    title: "Muur indelen op",
    names: {
      folder: "Map",
      style: "Stijl",
      artist: "Kunstenaar",
      year: "Jaar",
      tag: "Tag",
      collection: "Collectie",
    },
    byFilters: "Je filters maken nu de groepen.",
  },
  appearance: {
    title: "Weergave",
    names: { daylight: "Licht", evening: "Donker", device: "Auto" },
  },
  catalog: {
    yourArt: "Je kunst",
    // "12 minuten geleden bekeken", and "Gisteren bekeken".
    checked: (count, unit) => `${capitalized(ago(count, unit))} bekeken`,
    checkedJustNow: "Net bekeken",
    scanning: "Je kunstmap wordt doorgekeken…",
    behind:
      "Wijzigingen in je kunstmap hangen misschien nog niet aan de muur.",
    unwatched:
      "Artwall merkt op dit moment geen wijzigingen in je kunstmap. Laat je kunst opnieuw bekijken als je daar iets hebt veranderd.",
    rescan: "Opnieuw bekijken",
  },
  missing: {
    told: ({ works, copies }) => {
      const ofWorks = works
        ? { one: "kopie van een ander werk", other: "kopieën van andere werken" }
        : { one: "kopie van een werk", other: "kopieën van werken" };
      const what = all(
        [
          works && counted(works, { one: "werk", other: "werken" }),
          copies && counted(copies, ofWorks),
        ].filter((words) => words !== 0),
      );
      return plural(works + copies, {
        one: `Er ontbreekt ${what}. Artwall bewaart wat het erover weet, voor als het terug is.`,
        other: `Er ontbreken ${what}. Artwall bewaart wat het erover weet, voor als ze terug zijn.`,
      });
    },
    remove: "Definitief verwijderen",
    removing: "Wordt verwijderd…",
    question: ({ works, copies }) => {
      const what = [
        works &&
          counted(works, {
            one: "ontbrekend werk",
            other: "ontbrekende werken",
          }),
        copies &&
          counted(copies, {
            one: "ontbrekende kopie",
            other: "ontbrekende kopieën",
          }),
      ].filter((words) => words !== 0);
      return `${all(what)} definitief verwijderen?`;
    },
    warning: ({ works, copies }) =>
      [
        works > 0 &&
          `Wat je zelf invulde, je favorieten en wat de Curator vond bij ${plural(
            works,
            { one: "dit ontbrekende werk", other: "deze ontbrekende werken" },
          )} verdwijnen, voor iedereen die deze Artwall gebruikt.`,
        copies > 0 &&
          plural(copies, {
            one: "Het werk van de ontbrekende kopie blijft, zonder de markering van die map.",
            other:
              "De werken van de ontbrekende kopieën blijven, zonder de markeringen van die mappen.",
          }),
        "Je kunt dit niet ongedaan maken. Is er een schijf niet aangesloten, sluit die dan aan.",
      ]
        .filter(Boolean)
        .join(" "),
    keep: () => "Bewaren",
  },
};
