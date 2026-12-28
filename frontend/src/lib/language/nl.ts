import { codes } from "./codes/nl";
import type { en } from "./en";
import { nl as forms } from "./forms/nl";
import { nl as frame } from "./frame/nl";
import { nl as headings } from "./headings/nl";
import { nl as labels } from "./labels/nl";
import { nl as page } from "./page/nl";
import { nl as wall } from "./wall/nl";
import { dutch } from "./writing";

const { all, counted, number, plural } = dutch;

export const nl: typeof en = {
  codes,
  labels,
  headings,
  forms,
  frame,
  page,
  wall,
  tryAgain: "Opnieuw proberen",
  pictureUnavailable: "Afbeelding niet beschikbaar",
  number,
  works: (count) => counted(count, { one: "werk", other: "werken" }),
  places: {
    position: (place, total) => `${number(place)} van ${number(total)}`,
    inSection: (section, position) => `${section}, ${position}`,
    noOthers: "Er zijn geen andere werken over",
    noLongerAmong: (works) =>
      plural(works, {
        one: "Niet meer bij het andere werk",
        other: `Niet meer bij de ${number(works)} werken`,
      }),
    noLongerIn: (section) => `Niet meer in ${section}`,
    noLongerInGroup: "Niet meer in deze groep",
  },
  requests: {
    newerCode:
      "Artwall is bijgewerkt. Laad deze pagina opnieuw om te lezen wat hier staat.",
    failed: (status) => `Het verzoek is mislukt (${status}).`,
    noAnswer: () => "Er kwam geen bruikbaar antwoord van Artwall.",
  },
  frames: (names) => all(names),
  markChoice: {
    folder: {
      kinds: labels.kinds,
      follows: (kind) => `${kind}, zoals de map eromheen`,
    },
    picture: {
      kinds: { art: "Kunst", "ai-image": "AI-afbeelding", other: "Overig" },
      follows: (kind) => `${kind}, zoals de map`,
    },
  },
};
