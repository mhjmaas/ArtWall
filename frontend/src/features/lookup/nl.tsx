import { inside, named, opening } from "@/lib/language/sources/nl";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { all } = dutch;

export const nl: typeof en = {
  title: "Opzoeken",
  sources: "Bronnen",
  search: "Zoeken",
  words: "Woorden om naar te zoeken",
  results: "Resultaten",
  searchAgain: "Opnieuw zoeken",
  status: {
    searching: "Zoeken…",
    noWords: "Vul een titel of een kunstenaar in om naar te zoeken.",
    sourcesChanged:
      "Zoek opnieuw om de bronnen te gebruiken die nu aan staan.",
    searchingIn: (sources) => `Zoekt in ${all(sources.map(named))}…`,
    pick: "Kies het werk dat bij je afbeelding hoort.",
    pickMeanwhile: (sources) =>
      `Kies het werk dat bij je afbeelding hoort. Artwall zoekt nog in ${all(sources.map(named))}…`,
    nothing: "Niets gevonden. Probeer minder woorden, of alleen de titel.",
  },
  searchedFor: (sources, words, inItsLanguage) => (
    <>
      Gezocht {all(sources.map(inside))} naar “{inItsLanguage(words)}”.
    </>
  ),
  considered: {
    loading: "Wat de Curator overwoog, wordt geladen…",
    pick: "De Curator overwoog deze. Kies het werk dat bij je afbeelding hoort, of zoek opnieuw.",
    nothing: "Wat de Curator overwoog, is er niet meer. Zoek opnieuw.",
    notLoaded: (why) =>
      `Wat de Curator overwoog, kon niet worden geladen. ${why}`,
  },
  noSource: (link) => (
    <>Er staat geen bron aan. Zet er een aan bij {link("Bronnen voor gegevens")}.</>
  ),
  sourcesNotLoaded: (why) => `De bronnen konden niet worden geladen. ${why}`,
  notSearched: (source) => `${opening(source)} kon niet worden doorzocht.`,
  untitled: "Zonder titel",
  noPicture: "Geen afbeelding",
  pictureNotShared: "Afbeelding niet gedeeld",
  seeAt: (source, title, unseen) => (
    <>
      Bekijk het bij {named(source)}
      {unseen(`: ${title}, opent in een nieuw tabblad`)}
    </>
  ),
  loadingDetails: "De stijl en de beschrijving worden geladen…",
  detailsNotLoaded: (why) =>
    `De stijl en de beschrijving konden niet worden geladen. ${why}`,
  notSaved: (why) => `Dit kon niet worden opgeslagen. ${why}`,
};
