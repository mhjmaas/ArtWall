import { codes } from "./codes/nl";
import type { en } from "./en";
import { nl as labels } from "./labels/nl";

export const nl: typeof en = {
  codes,
  labels,
  requests: {
    failed: (status) => `Het verzoek is mislukt (${status}).`,
    noAnswer: () => "Er kwam geen bruikbaar antwoord van Artwall.",
  },
  markChoice: {
    folder: {
      kinds: { art: "Kunst", "ai-image": "AI-afbeeldingen", other: "Overig" },
      follows: (kind) => `${kind}, zoals de map eromheen`,
    },
    picture: {
      kinds: { art: "Kunst", "ai-image": "AI-afbeelding", other: "Overig" },
      follows: (kind) => `${kind}, zoals de map`,
    },
  },
};
