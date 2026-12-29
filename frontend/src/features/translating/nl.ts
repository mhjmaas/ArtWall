import { named } from "@/lib/language/sources/nl";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { all, counted, languageName, number, plural } = dutch;

const WORKS = { one: "werk", other: "werken" };

const meanwhile = (language: string) =>
  language === "en" ? "in de taal die ze hebben" : "in het Engels";

export const nl: typeof en = {
  lacking: (works, language) =>
    `De teksten bij ${counted(works, WORKS)} zijn nog niet in het ${languageName(language)}.`,
  sourcesKnow: (language) =>
    `Je bronnen kennen de titels en kunstenaars van veel werken in het ${languageName(language)}. Beschrijvingen blijven ${meanwhile(language)}, want die kan alleen de Curator vertalen.`,
  sourcesTold: (language) =>
    `Titels en beschrijvingen die je bronnen niet in het ${languageName(language)} hebben, blijven ${meanwhile(language)}, tot de Curator ze vertaalt.`,
  unanswered: (works, source) =>
    `Bij ${counted(works, WORKS)} ontbreekt nog een naam, omdat ${named(source)} geen antwoord gaf.`,
  fetch: "Titels en kunstenaars ophalen",
  connect: "Model verbinden",
  fetching: (language) =>
    `Artwall haalt titels en kunstenaars op in het ${languageName(language)}.`,
  done: (done, works) =>
    `${number(done)} van ${counted(works, WORKS)} ${plural(works, { one: "is", other: "zijn" })} klaar.`,
  waits: (sources) =>
    `Het gaat verder zodra ${all(sources.map(named))} weer ${plural(sources.length, { one: "aanstaat", other: "aanstaan" })}.`,
  next: (language) =>
    `Daarna haalt Artwall die in het ${languageName(language)} op.`,
  stop: "Stoppen",
  notStarted: (why) =>
    `De titels en kunstenaars konden niet worden opgehaald. ${why}`,
  notStopped: (why) => `Het stoppen is niet gelukt. ${why}`,
};
