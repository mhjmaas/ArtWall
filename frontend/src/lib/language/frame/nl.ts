import type { en } from "./en";

export const nl: typeof en = {
  state: {
    unknown: "Wordt gezocht…",
    connected: "Verbonden",
    asleep: "Slaapt",
    silent: "Geeft geen antwoord",
    forgotten: "Laat Artwall niet meer toe",
  },
  shows: (title) => `Toont ${title}`,
  showsOther: "Toont iets anders",
  showsNothing: "Nog niets van jou",
  favorite: "Favoriet",
  failed: "Dat is niet gelukt",
};
