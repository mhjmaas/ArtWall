import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { number } = dutch;

export const nl: typeof en = {
  field: "Map",
  loading: "Je mappen worden geladen…",
  choose: "Kies een map",
  chooseFirst: "Kies eerst een map.",
  isNew: "Een nieuwe map. Die wordt gemaakt als je de afbeelding toevoegt.",
  isEmpty: "Deze map is leeg.",
  artRoot: "Je kunstmap zelf",
  artRootNote: "Werken hierin hangen zonder kopje",
  noMark: "Geen markering",
  count: (works) => (works === 0 ? "Leeg" : number(works)),
  find: "Zoek een map",
  notLoaded: (why) => `De mappen konden niet worden geladen. ${why}`,
  noneCalled: (name) => `Er is geen map die “${name}” heet.`,
  list: "Mappen",
  showIn: (folder) => `Mappen in ${folder} tonen`,
  use: "Deze map gebruiken",
  holds: {
    question: "Wat zit er in deze map?",
    missing: "Kies wat er in deze map zit.",
    said: "Hiermee markeer je de map, zoals bij Instellingen.",
    marked: "Deze map was al gemarkeerd, en dat blijft zo.",
    asAround: (folder) =>
      `Zoals ${folder ? `“${folder}”` : "je kunstmap"}, de map eromheen.`,
    later: "Dit geldt ook voor alles wat je er later in zet.",
  },
  new: {
    start: "Nieuwe map",
    startIn: (folder) =>
      `Nieuwe map in ${folder ? `“${folder}”` : "je kunstmap"}`,
    name: "Naam van de nieuwe map",
    stop: "Geen nieuwe map",
    in: (folder) =>
      `In ${folder ? `“${folder}”` : "je kunstmap"}. De map wordt gemaakt als je de afbeelding toevoegt.`,
    called: (name) => `De map gaat “${name}” heten.`,
    isThere: (name) =>
      `“${name}” is er al, dus de afbeelding komt in die map.`,
  },
};
