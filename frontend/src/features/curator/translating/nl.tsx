import { named } from "@/lib/language/sources/nl";
import { about } from "@/lib/language/time/nl";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { counted, languageName, number, plural } = dutch;

const works = (count: number) =>
  counted(count, { one: "werk", other: "werken" });
const names = (count: number) =>
  counted(count, { one: "naam", other: "namen" });
const namesOf = (count: number) =>
  counted(count, {
    one: "naam van een kunstenaar of in je lijsten",
    other: "namen van kunstenaars of in je lijsten",
  });
const could = (count: number) => plural(count, { one: "kon", other: "konden" });
const inThe = (language: string) => `in het ${languageName(language)}`;
const to = (language: string) => `naar het ${languageName(language)}`;

const stay = (language: string) =>
  language === "en" ? " in de eigen taal." : " in het Engels.";

export const nl: typeof en = {
  working: "De Curator vertaalt",
  done: "Het vertalen is klaar",
  nothing: "Er is niets vertaald",
  more: {
    now: ({
      language,
      step,
      works,
      names,
      names_done: done,
      seconds_left: left,
    }) => {
      const start = `Naar het ${languageName(language)}`;
      if (step === "sources") {
        return `${start}. Eerst worden de titels en kunstenaars opgehaald die je bronnen hebben.`;
      }
      if (step === "names") {
        return works
          ? `${start}. Eerst de namen van kunstenaars en in je lijsten: ${number(done)} van ${number(names)}.`
          : `${start}. Het gaat om de namen van kunstenaars en in je lijsten.`;
      }
      return left === null
        ? `${start}. Na de eerste werken zie je hoelang het nog duurt.`
        : `${start}, nog ${about(left)}`;
    },
    finishing: (language) =>
      `Naar het ${languageName(language)}. Waar de Curator nu mee bezig is, komt nog af. Daarna stopt het.`,
    nothing: (language) =>
      `Er was niets meer te vertalen ${to(language)}, of het lukte niet.`,
    pausing: (language) =>
      `Waar de Curator mee bezig is, komt nog af. Daarna stopt het vertalen ${to(language)}.`,
    paused: (language) =>
      `De Curator gaat straks verder met vertalen ${to(language)}.`,
    done: (language, seconds) => {
      const start = `Naar het ${languageName(language)}`;
      return seconds === null ? start : `${start}, in ${about(seconds)}`;
    },
    lost: (language, why) =>
      `De Curator was aan het vertalen ${to(language)}. ${why}`,
  },
  countedWorks: (count, small) => (
    <>
      {number(count)} {small(plural(count, { one: "werk", other: "werken" }))}
    </>
  ),
  countedNames: (count, small) => (
    <>
      {number(count)} {small(plural(count, { one: "naam", other: "namen" }))}
    </>
  ),
  ofNames: (done, of, small) => (
    <>
      {number(done)} {small(`van ${names(of)}`)}
    </>
  ),
  namesDone: (done, of) => `${number(done)} van ${names(of)}`,
  tally: {
    done: "Klaar",
    toDo: "Nog te doen",
    failed: "Niet vertaald",
    noTitle: "Titel ontbreekt nog",
  },
  then: {
    curates: (count) =>
      `Daarna cureert de Curator ${counted(count, { one: "nieuw werk", other: "nieuwe werken" })}.`,
    translates: (count, language) =>
      `Daarna vertaalt de Curator ${works(count)} ${to(language)}.`,
    translatesNames: (language) =>
      `Daarna vertaalt de Curator de namen van kunstenaars en in je lijsten ${to(language)}.`,
    goesOnIn: (language) => `Daarna gaat het verder ${inThe(language)}.`,
  },
  now: {
    translating: (minutes) => {
      if (minutes < 1) {
        return "Nu aan de beurt";
      }
      return minutes === 1
        ? "Nu aan de beurt, al een minuut"
        : `Nu aan de beurt, al ${number(minutes)} minuten`;
    },
    texts: "Vertaalt de teksten",
    names: "Namen van kunstenaars en in je lijsten",
    fetching: "Worden nu opgehaald",
    fromSources: "Titels en kunstenaars uit je bronnen",
  },
  translated: "Vertaald",
  notTranslated: "Kon niet worden vertaald",
  problems: {
    works: (count) => `${works(count)} ${could(count)} niet worden vertaald.`,
    worksTo: (count, language) =>
      `${works(count)} ${could(count)} niet ${to(language)} worden vertaald.`,
    names: (count) => `${namesOf(count)} ${could(count)} niet worden vertaald.`,
    namesTo: (count, language) =>
      `${namesOf(count)} ${could(count)} niet ${to(language)} worden vertaald.`,
    keepWorks: (count, language) =>
      plural(count, { one: "Het blijft", other: "Ze blijven" }) +
      stay(language),
    keepNames: (count, language) =>
      plural(count, { one: "Die blijft", other: "Ze blijven" }) +
      stay(language),
    unanswered: (count, titles, language, source) => {
      const lack = plural(count, { one: "heeft", other: "hebben" });
      const why = `omdat ${named(source)} geen antwoord gaf.`;
      if (titles === count) {
        return `${works(count)} ${lack} geen titel ${inThe(language)}, ${why}`;
      }
      return titles === 0
        ? `${works(count)} ${lack} geen naam van de kunstenaar ${inThe(language)}, ${why}`
        : `${works(count)} ${lack} geen titel of geen naam van de kunstenaar ${inThe(language)}, ${why}`;
    },
    againWorks: (count) =>
      plural(count, {
        one: "Dit opnieuw proberen",
        other: "Deze opnieuw proberen",
      }),
    // "Deze naam", also for one.
    againNames: () => "Deze opnieuw proberen",
    show: () => "Tonen",
    notOrdered: (why) => `Het vertalen kon niet beginnen. ${why}`,
  },
  menu: (left) => (left === null ? "Vertaalt" : `Vertaalt, nog ${about(left)}`),
  chip: (percent) =>
    percent === null ? "Vertalen" : `Vertalen, ${number(percent)}%`,
  noModel: {
    title: "De Curator heeft geen model",
    text: (language, curates, translatesFirst) => {
      const once = "zodra er een model is verbonden.";
      if (!curates) {
        return `Het vertalen ${to(language)} gaat verder ${once}`;
      }
      const many = counted(curates, {
        one: "nieuw werk",
        other: "nieuwe werken",
      });
      return translatesFirst
        ? `Het vertalen ${to(language)} gaat verder ${once} Daarna cureert de Curator ${many}.`
        : `De Curator gaat ${many} cureren ${once} Daarna gaat het vertalen ${to(language)} verder.`;
    },
  },
};
