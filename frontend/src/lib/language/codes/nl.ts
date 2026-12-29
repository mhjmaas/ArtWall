import { dutch } from "@/lib/language/writing";
import type { CodeWords } from "./list";
import { adding } from "./adding/nl";
import { curator, curatorModel } from "./curator/nl";
import { curatorEndings } from "./curator-endings/nl";
import {
  curatorFailures,
  curatorReasons,
} from "./curator-failures/nl";
import { curatorGaveUp, curatorNotes } from "./curator-notes/nl";
import { curatorNow, curatorSteps } from "./curator-steps/nl";
import { lookup } from "./lookup/nl";
import { sending } from "./sending/nl";
import { webSearch } from "./web-search/nl";

const { allCounted, number, plural } = dutch;

export const codes: CodeWords = {
  adding,
  curator,
  "curator-model": curatorModel,
  "curator-now": curatorNow,
  "curator-steps": curatorSteps,
  "curator-failures": curatorFailures,
  "curator-reasons": curatorReasons,
  "curator-endings": curatorEndings,
  "curator-notes": curatorNotes,
  "curator-gave-up": curatorGaveUp,
  lookup,
  sending,
  "web-search": webSearch,
  requests: {
    "not-accepted": "Dit kan Artwall niet gebruiken.",
    "request-left": "Het verzoek is afgebroken.",
  },
  forms: {
    "text-expected": "Vul tekst in.",
    "characters-not-shown":
      "Haal de tekens weg die niet getoond kunnen worden.",
    "text-too-long": ({ most }) => `Gebruik hoogstens ${number(most)} tekens.`,
    "name-missing": "Vul een naam in.",
    "key-not-accepted":
      "Een sleutel heeft alleen letters, cijfers en leestekens, zonder spaties.",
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
      const missing = allCounted(
        [works, { one: "werk", other: "werken" }],
        [copies, { one: "kopie", other: "kopieën" }],
      );
      const are = plural(works + copies, {
        one: "ontbreekt",
        other: "ontbreken",
      });
      return `Er ${are} nu ${missing}, dus er is niets verwijderd.`;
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
  editing: {
    "title-missing": "Vul een titel in.",
    "year-not-accepted": ({ first, last }) =>
      `Gebruik een heel getal van ${first} tot en met ${last}.`,
    "kind-not-accepted": "Kies Kunst, AI-afbeelding of Overig.",
    "names-expected": "Vul een lijst met namen in.",
    "name-too-long": ({ most }) =>
      `Gebruik hoogstens ${number(most)} tekens voor een naam.`,
    "too-many-names": ({ most }) => `Gebruik hoogstens ${number(most)} namen.`,
    "style-not-in-list": "Kies een stijl uit de lijst, of geen.",
    "style-found-too-long-ago":
      "Deze stijl is te lang geleden gevonden. Zoek hem opnieuw op, of kies er een uit de lijst.",
    "same-artist-changed":
      "Deze kunstenaar is intussen veranderd, dus er is niets opgeslagen. Kijk nog eens naar de naam, en sla dan op.",
    "nothing-to-save": "Er is niets om op te slaan.",
  },
  lists: {
    "list-not-there": "Deze lijst is er niet.",
    "entry-not-there": "Dit staat niet in deze lijst.",
    "suggestion-not-there": "De Curator stelt dit niet voor.",
    "no-lists-suggested": "Er wacht geen voorstel van de Curator.",
    "style-exists": ({ name }) => `Er is al een stijl “${name}”.`,
    "tag-exists": ({ name }) => `Er is al een tag “${name}”.`,
    "collection-exists": ({ name }) => `Er is al een collectie “${name}”.`,
  },
  folders: {
    "folder-not-there": () => "Deze map zit niet in je kunstmap.",
  },
  language: {
    "language-not-offered": "Artwall heeft deze taal niet.",
  },
  "starting-over": {
    "catalog-not-copied":
      "Artwall kon geen kopie van je catalogus bewaren en is daarom niet opnieuw begonnen. Je catalogus, instellingen en sleutels zijn zoals ze waren. Misschien is de schijf vol.",
    "not-everything-removed":
      "Je catalogus is nu leeg, maar Artwall kon de rest niet verwijderen. Probeer het opnieuw.",
  },
};
