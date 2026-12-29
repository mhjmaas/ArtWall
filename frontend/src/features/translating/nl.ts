import { named } from "@/lib/language/sources/nl";
import { about } from "@/lib/language/time/nl";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { all, counted, languageName, number, plural } = dutch;

const WORKS = { one: "werk", other: "werken" };
const ARE = { one: "is", other: "zijn" };
const GOT_ANOTHER = {
  one: "het een andere match kreeg",
  other: "ze een andere match kregen",
};

const meanwhile = (language: string) =>
  language === "en" ? "in de taal die ze hebben" : "in het Engels";

export const nl: typeof en = {
  lacking: (works, language) =>
    `De teksten bij ${counted(works, WORKS)} zijn nog niet in het ${languageName(language)}.`,
  namesLacking: (language) =>
    `Sommige namen in je lijsten zijn nog niet in het ${languageName(language)}.`,
  namesUntil: (language) =>
    `Je ziet ze ${meanwhile(language)}, tot de Curator ze vertaalt.`,
  worksUntil: (language) =>
    `Je ziet ze ${meanwhile(language)}, tot de Curator ze vertaalt. Titels en kunstenaars komen het eerst.`,
  takes: (seconds, language) =>
    `${seconds === null ? "Dit gebeurt op de achtergrond." : `Dit duurt ${about(seconds)}, op de achtergrond.`} AI-afbeeldingen en overige afbeeldingen doen niet mee, en nieuwe kunst is meteen in het ${languageName(language)}.`,
  translate: (language) => `Vertalen naar het ${languageName(language)}`,
  sourcesKnow: (language) =>
    `Je bronnen kennen de titels en kunstenaars van veel werken in het ${languageName(language)}. Beschrijvingen blijven ${meanwhile(language)}, want die kan alleen de Curator vertalen.`,
  sourcesTold: (language) =>
    `Titels en beschrijvingen die je bronnen niet in het ${languageName(language)} hebben, blijven ${meanwhile(language)}, tot de Curator ze vertaalt.`,
  unanswered: (works, source) =>
    `Bij ${counted(works, WORKS)} ontbreekt nog een naam, omdat ${named(source)} geen antwoord gaf.`,
  fetch: "Titels en kunstenaars ophalen",
  connect: "Model verbinden",
  byItself: (works) =>
    `De Curator vertaalt ${counted(works, WORKS)} opnieuw, omdat ${plural(works, GOT_ANOTHER)}.`,
  byItselfTo: (languages) =>
    `Naar ${all(languages.map((one) => `het ${languageName(one)}`))}, na al het andere dat wacht.`,
  nextByItself: (works) =>
    `Daarna vertaalt de Curator ${counted(works, WORKS)} opnieuw, omdat ${plural(works, GOT_ANOTHER)}.`,
  allDone: (language) => `Alles is in het ${languageName(language)}.`,
  betterModel:
    "Voor als je een beter model hebt verbonden. Het vervangt alleen wat de Curator vertaalde.",
  translateAgain: "Opnieuw vertalen",
  rest: {
    title: (language) =>
      language === "en"
        ? "De titels bij deze werken zijn er al, maar de beschrijvingen zijn nog in een andere taal."
        : "De titels bij deze werken zijn er al, maar de beschrijvingen zijn nog in het Engels.",
    canDo: "Je model kan de rest vertalen.",
    canDoNames: "Je model kan ze vertalen.",
    translate: (language) => `Vertalen naar het ${languageName(language)}`,
  },
  translating: (language) =>
    `De Curator vertaalt naar het ${languageName(language)}.`,
  stillTranslating: (language) =>
    `De Curator vertaalt nog naar het ${languageName(language)}.`,
  untilStopped: (language) =>
    `Dat gaat door in het ${languageName(language)}, tot je het stopt.`,
  curatorWaits: {
    "no-model": "Het gaat verder zodra er weer een model verbonden is.",
    "no-answer": "Het wacht, omdat het model geen antwoord geeft.",
    paused: "Het wacht, omdat de Curator gepauzeerd is.",
  },
  openCurator: "De Curator openen",
  stopTranslating: "Stoppen met vertalen",
  fetching: (language) =>
    `Artwall haalt titels en kunstenaars op in het ${languageName(language)}.`,
  done: (done, works) =>
    `${number(done)} van ${counted(works, WORKS)} ${plural(works, ARE)} klaar.`,
  namesDone: (done, names) =>
    `${number(done)} van ${counted(names, { one: "naam", other: "namen" })} ${plural(names, ARE)} klaar.`,
  waits: (sources) =>
    `Het gaat verder zodra ${all(sources.map(named))} weer ${plural(sources.length, { one: "aanstaat", other: "aanstaan" })}.`,
  next: (language) =>
    `Daarna haalt Artwall die in het ${languageName(language)} op.`,
  nextTranslated: (language) =>
    `Daarna gaat het verder in het ${languageName(language)}.`,
  stop: "Stoppen",
  notStarted: (why) =>
    `De titels en kunstenaars konden niet worden opgehaald. ${why}`,
  notTranslated: (why) => `Het vertalen kon niet beginnen. ${why}`,
  notStopped: (why) => `Het stoppen is niet gelukt. ${why}`,
};
