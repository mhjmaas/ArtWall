import { dutch } from "../writing";
import type { CodeWords } from "./list";

const { all, counted, plural } = dutch;

export const codes: CodeWords = {
  requests: {
    "not-accepted": "Dit kan Artwall niet gebruiken.",
  },
  wall: {
    "artwork-not-found": "Artwall heeft dit werk niet meer.",
    "after-not-accepted": "De muur is veranderd sinds die werd geladen.",
    "collections-not-accepted": "Dit soort collectie kent Artwall niet.",
  },
  thumbnails: {
    "picture-file-missing": "Het bestand van deze afbeelding is er niet.",
    "thumbnail-not-made":
      "Artwall kan geen kleine kopie van deze afbeelding maken.",
  },
  scanning: {
    "art-folder-missing": ({ folder }) =>
      `Je kunstmap ${folder} is er niet. Kijk of de schijf of de netwerkmap verbonden is, en of Artwall op de juiste map is ingesteld.`,
    "art-folder-is-file": ({ folder }) =>
      `Je kunstmap ${folder} is een bestand. Stel Artwall in op de map waar het in zit.`,
    "no-art-found":
      "Er is geen kunst gevonden in je kunstmap, dus de laatste catalogus blijft bewaard.",
    "scan-failed":
      "Er ging iets mis toen Artwall je kunstmap bekeek. In het logboek van Artwall staat meer.",
    "scan-cancelled": "Het bekijken van je kunstmap is afgebroken.",
    "nothing-missing": "Er ontbreekt niets meer, dus er is niets verwijderd.",
    "other-works-missing": ({ works, copies }) => {
      const missing = [
        works && counted(works, { one: "werk", other: "werken" }),
        copies && counted(copies, { one: "kopie", other: "kopieën" }),
      ].filter((words) => words !== 0);
      const are = plural(works + copies, {
        one: "ontbreekt",
        other: "ontbreken",
      });
      return `Er ${are} nu ${all(missing)}, dus er is niets verwijderd.`;
    },
  },
  "saved-searches": {
    "saved-search-name-missing": "Geef de opgeslagen zoekopdracht een naam.",
    "saved-search-exists": ({ name }) =>
      `Er is al een opgeslagen zoekopdracht met de naam “${name}”.`,
    "saved-search-not-found": ({ name }) =>
      `Er is geen opgeslagen zoekopdracht “${name}” meer.`,
  },
  deleting: {
    "artwork-changed":
      "Het werk of een bestand ervan is veranderd, dus er is niets verwijderd. Probeer het opnieuw.",
    "files-not-deleted":
      "Artwall kon het werk niet verwijderen, omdat de bestanden niet gewijzigd konden worden.",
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
