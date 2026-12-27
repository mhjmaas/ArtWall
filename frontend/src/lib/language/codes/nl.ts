import type { CodeWords } from "./list";

export const codes: CodeWords = {
  requests: {
    "not-accepted": "Dit kan Artwall niet gebruiken.",
  },
  folders: {
    "folder-not-there": () => "Deze map zit niet in je kunstmap.",
  },
  "starting-over": {
    "catalog-not-copied":
      "Artwall kon geen kopie van je catalogus bewaren en is daarom niet opnieuw begonnen. Je catalogus, instellingen en sleutels zijn zoals ze waren. Misschien is de schijf vol.",
    "not-everything-removed":
      "Je catalogus is nu leeg, maar Artwall kon de rest niet verwijderen. Probeer het opnieuw.",
  },
};
