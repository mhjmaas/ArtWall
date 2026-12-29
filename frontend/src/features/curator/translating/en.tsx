import type { ReactNode } from "react";
import type { TranslatingNow } from "./translatingApi";
import { named } from "@/lib/language/sources/en";
import { about } from "@/lib/language/time/en";
import { english } from "@/lib/language/writing";

const { counted, languageName, number, plural } = english;

type Small = (words: string) => ReactNode;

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

const again = (count: number) =>
  plural(count, { one: "Try this again", other: "Try these again" });

/** What the Curator's page, the ledge, and the menu say while it translates, and
 * afterwards. A language is a code. */
export const en = {
  /** The headings of the page. */
  working: "The Curator is translating",
  done: "Translating is done",
  /** In its place when no work or name got anything. */
  nothing: "Nothing was translated",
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
    /** After stopping, while it was busy with something. */
    finishing: (language: string) =>
      `To ${languageName(language)}. It finishes what it is at, and then stops.`,
    /** Below the heading for that. */
    nothing: (language: string) =>
      `Nothing was left to translate to ${languageName(language)}, or it did not work.`,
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
  /** What an order translated, with everything but the number small. */
  countedWorks: (count: number, small: Small): ReactNode => (
    <>
      {number(count)} {small(plural(count, { one: "work", other: "works" }))}
    </>
  ),
  countedNames: (count: number, small: Small): ReactNode => (
    <>
      {number(count)} {small(plural(count, { one: "name", other: "names" }))}
    </>
  ),
  /** The same for how far an order of names alone is. */
  ofNames: (done: number, of: number, small: Small): ReactNode => (
    <>
      {number(done)} {small(`of ${names(of)}`)}
    </>
  ),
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
    keepWorks: keep,
    keepNames: keep,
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
    againWorks: again,
    againNames: again,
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
    /** With how many works wait to be curated, and which of the two goes first. */
    text: (language: string, curates: number, translatesFirst: boolean) => {
      const to = `translating to ${languageName(language)}`;
      const once = "once a model is connected.";
      if (!curates) {
        return `It goes on ${to} ${once}`;
      }
      const many = counted(curates, { one: "new work", other: "new works" });
      return translatesFirst
        ? `It goes on ${to} ${once} Then it curates ${many}.`
        : `It curates ${many} ${once} Then it goes on ${to}.`;
    },
  },
};
