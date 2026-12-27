import type { en } from "./en";

export const nl: typeof en = {
  random: "Willekeurig werk",
  open: "Willekeurig werk openen",
  unavailable: {
    "no-match": "Niets past bij je zoekwoorden en filters",
    "no-art": "Er is nog geen kunst",
  },
  noneLeft: "Er is geen werk meer om uit te kiezen.",
  notChosen: (why) => `Er kon geen willekeurig werk worden gekozen. ${why}`,
};
