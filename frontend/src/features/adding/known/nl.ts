import type { en } from "./en";

const returns =
  "Het werk ontbrak. Voeg de afbeelding toe, dan komt het terug, met alles wat erover bekend is.";

export const nl: typeof en = {
  hangs: {
    title: "Deze afbeelding hangt al aan je muur",
    whole:
      "Artwall voegt niets dubbel toe. Je kunt er wel een uitsnede van toevoegen.",
    crop: "De uitsnede komt ernaast te hangen, als eigen werk.",
  },
  returns: {
    title: "Artwall kent deze afbeelding",
    text: returns,
    folderGone: (folder) =>
      `${returns} De map “${folder}” is er nu niet.`,
  },
  alike: {
    looking: "Artwall kijkt of je dit al hebt…",
    title: "Misschien heb je dit al",
    text: "Je kunt deze ook toevoegen, als eigen werk.",
  },
  useDetails: "Gegevens overnemen",
  undo: "Ongedaan maken",
  open: "Openen",
};
