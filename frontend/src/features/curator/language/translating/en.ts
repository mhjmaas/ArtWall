import type { TranslatingNow } from "@/features/curator/translatingApi";
import { named } from "@/lib/language/sources/en";
import { about } from "@/lib/language/time/en";
import { english } from "@/lib/language/writing";

const { counted, languageName, number, plural } = english;

const works = (count: number) =>
  counted(count, { one: "work", other: "works" });
const names = (count: number) =>
  counted(count, { one: "name", other: "names" });

/** Names of both, as nobody counts them apart. */
const namesOf = (count: number) =>
  counted(count, {
    one: "name of an artist or in your lists",
    other: "names of artists or in your lists",
  });

/** What a text shows in as long as it is not translated into a language. */
const keep = (count: number, language: string) => {
  const own = plural(count, { one: "It keeps its", other: "They keep their" });
  return language === "en" ? `${own} own language.` : `${own} English.`;
};

/** What the Curator's page, the ledge, and the menu say while it translates, and
 * afterwards. A language is a code. */
export const en = {
  /** The headings of the page. */
  working: "The Curator is translating",
  done: "Translating is done",
  /** Below the heading. */
  more: {
    /** How far it is, before the time that is left can be told. */
    now: ({
      language,
      step,
      works,
      names,
      names_done: done,
      seconds_left: left,
    }: TranslatingNow) => {
      const to = `To ${languageName(language)}`;
      if (step === "sources") {
        return `${to}. First it fetches the titles and artists that your sources have.`;
      }
      if (step === "names") {
        return works
          ? `${to}. First it translates the names of artists and lists: ${number(done)} of ${number(names)}.`
          : `${to}. It translates the names of artists and lists.`;
      }
      return left === null
        ? `${to}. It works out how long this takes from the first works.`
        : `${to}, ${about(left)} left`;
    },
    pausing: (language: string) =>
      `It finishes what it is busy with, then stops translating to ${languageName(language)}.`,
    paused: (language: string) =>
      `It goes on translating to ${languageName(language)} where it stopped.`,
    /** Once it is done: how long that took, or null when nobody knows. */
    done: (language: string, seconds: number | null) => {
      const to = `To ${languageName(language)}`;
      return seconds === null ? to : `${to}, in ${about(seconds)}`;
    },
    /** Before why it waits. */
    lost: (language: string, why: string) =>
      `It was translating to ${languageName(language)}. ${why}`,
  },
  /** What an order translated, behind the large number. */
  countedWorks: (count: number) =>
    plural(count, { one: "work", other: "works" }),
  countedNames: (count: number) =>
    plural(count, { one: "name", other: "names" }),
  /** Behind the large number, for an order of names alone. */
  ofNames: (of: number) => `of ${names(of)}`,
  namesDone: (done: number, of: number) => `${number(done)} of ${names(of)}`,
  tally: {
    done: "Done",
    toDo: "To do",
    failed: "Not translated",
    noTitle: "Title still missing",
  },
  /** What goes on after what the page tells of first. */
  then: {
    curates: (count: number) =>
      `Then it curates ${counted(count, { one: "new work", other: "new works" })}.`,
    translates: (count: number, language: string) =>
      `Then it translates ${works(count)} to ${languageName(language)}.`,
    translatesNames: (language: string) =>
      `Then it translates the names of artists and lists to ${languageName(language)}.`,
    goesOnIn: (language: string) =>
      `After that, it goes on in ${languageName(language)}.`,
  },
  now: {
    /** Above the work that it is at, for some whole minutes. */
    translating: (minutes: number) => {
      if (minutes < 1) {
        return "Now translating";
      }
      return minutes === 1
        ? "Now translating, for a minute"
        : `Now translating, for ${number(minutes)} minutes`;
    },
    texts: "Translating its texts",
    /** In place of a work, before the works have their turn. */
    names: "Names of artists and lists",
    fetching: "Now fetching",
    fromSources: "Titles and artists from your sources",
  },
  translated: "Translated",
  notTranslated: "Could not be translated",
  /** What did not work. The heading names the language when it is not that of the page. */
  problems: {
    works: (count: number) => `${works(count)} could not be translated.`,
    worksTo: (count: number, language: string) =>
      `${works(count)} could not be translated to ${languageName(language)}.`,
    names: (count: number) => `${namesOf(count)} could not be translated.`,
    namesTo: (count: number, language: string) =>
      `${namesOf(count)} could not be translated to ${languageName(language)}.`,
    keep,
    /** Works without a title or the name of their artist, with how many lack a title. */
    unanswered: (
      count: number,
      titles: number,
      language: string,
      source: string,
    ) => {
      const name = languageName(language);
      const lack = plural(count, { one: "has", other: "have" });
      const why = `because ${named(source)} did not answer.`;
      if (titles === count) {
        return `${works(count)} ${lack} no ${name} title, ${why}`;
      }
      return titles === 0
        ? `${works(count)} ${lack} no ${name} name of the artist, ${why}`
        : `${works(count)} ${lack} no ${name} title or name of the artist, ${why}`;
    },
    again: (count: number) =>
      plural(count, { one: "Try this again", other: "Try these again" }),
    show: (count: number) =>
      plural(count, { one: "Show it", other: "Show them" }),
    notOrdered: (why: string) => `The translation could not be started. ${why}`,
  },
  menu: (left: number | null) =>
    left === null ? "Translating" : `Translating, ${about(left)} left`,
  /** On the ledge of the wall. Null when nobody counts how far it is. */
  chip: (percent: number | null) =>
    percent === null ? "Translating" : `Translating, ${number(percent)}%`,
  /** Without a model, while an order waits for one. */
  noModel: {
    title: "The Curator has no model",
    text: (language: string) =>
      `It goes on translating to ${languageName(language)} once a model is connected.`,
  },
};
