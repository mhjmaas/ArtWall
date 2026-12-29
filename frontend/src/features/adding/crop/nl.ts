import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { decimal, number } = dutch;

const left = (much: string) => `${much} van de afbeelding is over.`;

export const nl: typeof en = {
  choice: {
    label: "Wat Artwall bewaart",
    whole: "Hele afbeelding",
    crop: "Bijsnijden tot 16:9",
  },
  keys: "De uitsnede. Verplaats die met de pijltjestoetsen, zoom met plus en min, en begin opnieuw met 0.",
  zoom: {
    label: "Zoom",
    out: "Uitzoomen",
    in: "Inzoomen",
    times: (factor) => `${decimal(factor)} keer`,
  },
  startOver: "Opnieuw beginnen",
  left: {
    all: "De hele afbeelding is over.",
    nearlyAll: "Bijna de hele afbeelding is over.",
    nineTenths: left("Negen tiende"),
    fourFifths: left("Vier vijfde"),
    threeQuarters: left("Driekwart"),
    twoThirds: left("Twee derde"),
    threeFifths: left("Drie vijfde"),
    half: "De helft van de afbeelding is over.",
    twoFifths: left("Twee vijfde"),
    third: left("Maar een derde"),
    quarter: left("Maar een kwart"),
    fifth: left("Maar een vijfde"),
    tenth: left("Maar een tiende"),
    little: left("Maar een klein deel"),
  },
  hint: {
    move: "Sleep de afbeelding om die te verplaatsen.",
    upOrDown: "Sleep de afbeelding omhoog of omlaag, of zoom in.",
    leftOrRight: "Sleep de afbeelding naar links of rechts, of zoom in.",
    zoomIn: "Zoom in om dichterbij bij te snijden.",
  },
  soft: (width, height) =>
    `Deze uitsnede heeft ${number(width)} × ${number(height)} pixels, en de Frame toont er 3.840 × 2.160. Daar kan het wat onscherp zijn.`,
  moves:
    "Deze afbeelding beweegt. De uitsnede is een stilstaand beeld van het begin.",
};
