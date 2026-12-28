import type { WordsOf } from "@/lib/language/codes/list";
import { dutch } from "@/lib/language/writing";

const { counted, timeLimit } = dutch;

const REQUESTS = { one: "vraag", other: "vragen" };

const UNCHANGED = "Er is niets aan dit werk veranderd.";
const STAY = "Je lijsten blijven zoals ze zijn.";

export const curatorEndings: WordsOf<"curator-endings"> = {
  curated: "Gecureerd.",
  "no-match-found": "Geen match gevonden. In de notities staat waarom.",
  "no-art-any-more": `Dit werk is geen kunst meer. ${UNCHANGED}`,
  "work-gone": "Dit werk zit niet meer in je kunstmap.",
  "works-without-model": `De Curator heeft geen model. ${UNCHANGED}`,
  "model-lost": `Het model geeft geen antwoord. ${UNCHANGED}`,
  "waits-for-wikiart": "Dit werk wacht tot WikiArt weer beschikbaar is.",
  "tries-again": ({ why }) =>
    `${why} ${UNCHANGED} De Curator probeert het opnieuw.`,
  "stopped-by-requests": ({ requests }) =>
    `Gestopt na ${counted(requests, REQUESTS)} aan het model.`,
  "stopped-by-time": ({ seconds }) => `Gestopt na ${timeLimit(seconds)}.`,
  "tools-misused":
    "Gestopt: het model bleef vragen om wat de hulpmiddelen niet kunnen.",
  "answers-unusable":
    "Gestopt: de antwoorden van het model waren niet bruikbaar.",
  "art-kept-changing":
    "Gestopt: je kunst of de mappen veranderden intussen steeds opnieuw.",
  "nothing-saved": "De Curator was klaar zonder gegevens op te slaan.",
  "went-wrong": "Er ging iets mis.",
  "lists-stopped": `Gestopt. ${STAY}`,
  "lists-without-model": `De Curator heeft geen model. ${STAY}`,
  "lists-went-wrong": `Er ging iets mis. ${STAY}`,
  "lists-none": `De Curator was klaar zonder voorstel. ${STAY}`,
  "lists-stopped-by-requests": ({ requests }) =>
    `Gestopt na ${counted(requests, REQUESTS)} aan het model, zonder voorstel. ${STAY}`,
  "lists-stopped-by-time": ({ seconds }) =>
    `Gestopt na ${timeLimit(seconds)}, zonder voorstel. ${STAY}`,
  "lists-tools-misused": `Gestopt zonder voorstel: het model bleef vragen om wat de hulpmiddelen niet kunnen. ${STAY}`,
  "lists-answers-unusable": `Gestopt zonder voorstel: de antwoorden van het model waren niet bruikbaar. ${STAY}`,
  "lists-art-kept-changing": `Gestopt zonder voorstel: je kunst of de mappen veranderden intussen steeds opnieuw. ${STAY}`,
  "lists-model-unreachable": `Gestopt zonder voorstel: het model was niet bereikbaar. ${STAY}`,
  "lists-ready": "De Curator heeft een voorstel.",
  "lists-nothing-new": "De Curator heeft geen nieuwe suggesties.",
  "lists-additions": ({ entries }) =>
    `De Curator heeft ${counted(entries, { one: "suggestie", other: "suggesties" })}.`,
};
