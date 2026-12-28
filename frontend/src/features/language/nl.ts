import type { en } from "./en";

export const nl: typeof en = {
  part: {
    name: "Taal",
    title: "Taal",
    hint: "Voor alles in Artwall, en voor wat de Curator schrijft.",
  },
  noAnswer:
    "Artwall geeft nog geen antwoord. Je kunt verdergaan, en de taal later wijzigen.",
  notChosen: (why) => `De taal kon niet worden gewijzigd. ${why}`,
};
