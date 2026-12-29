import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { counted } = dutch;

export const nl: typeof en = {
  unreachable: {
    title: "Artwall is niet bereikbaar",
    sentence: "Artwall is niet bereikbaar.",
    advice:
      "Kijk of Artwall aan staat en of dit apparaat op je netwerk zit. De muur komt vanzelf terug.",
  },
  loading: "De kunst wordt geladen…",
  notLoaded: {
    title: "De muur kon niet worden geladen",
    catalog: (why) => `De catalogus kon niet worden geladen. ${why}`,
    more: (why) => `Meer kunst kon niet worden geladen. ${why}`,
  },
  noMatch: {
    title: "Hier hangt niets wat bij dat alles past",
    advice:
      "Haal een filter weg, of probeer minder woorden. Met elk filter hangt er minder.",
    clear: "Zoekwoorden en filters wissen",
  },
  firstScan: {
    title: "Je kunst wordt opgehangen",
    text: "Artwall kijkt je kunstmap door. De eerste keer kan dat even duren.",
  },
  arriving: {
    title: "Je kunst komt eraan",
    text: "Alles hangt hier zodra de wijzigingen in je kunstmap klaar zijn.",
  },
  empty: {
    title: "Deze muur is nog leeg",
    advice:
      "Voeg hier je eerste afbeelding toe, of kopieer kunst naar je kunstmap. Artwall merkt dat vanzelf.",
  },
  addPicture: "Afbeelding toevoegen",
  rescan: "Kunst opnieuw bekijken",
  scan: {
    notScanned: "Je kunst kon niet worden bekeken",
    notStarted:
      "Artwall is niet bereikbaar, dus misschien wordt je kunst niet opnieuw bekeken.",
    notCompleted: (why) => `Je kunst kon niet helemaal worden bekeken. ${why}`,
    soFar: (works) =>
      `${counted(works, { one: "werk", other: "werken" })} tot nu toe`,
    completed: (works) =>
      `Je kunst is bekeken: ${counted(works, { one: "werk", other: "werken" })}`,
    steps: {
      loading: "De catalogus wordt geladen…",
      ready: "De catalogus is klaar",
      changing:
        "Er verandert iets in je kunstmap. De muur volgt zodra dat klaar is.",
      queued: "Er is iets veranderd. Je kunst wordt zo opnieuw bekeken…",
      scanning: "Je kunst wordt bekeken…",
      failed: "Je kunst kon niet worden bekeken",
      unreachable: "Artwall is niet bereikbaar",
    },
  },
};
