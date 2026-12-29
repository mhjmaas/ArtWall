import { named } from "@/lib/language/sources/en";
import { about } from "@/lib/language/time/en";
import { english } from "@/lib/language/writing";
import type { CuratorWaitsFor } from "./api";

const { all, counted, languageName, number, plural } = english;

const WORKS = { one: "work", other: "works" };
const ARE = { one: "is", other: "are" };
const GOT_ANOTHER = {
  one: "it got another match",
  other: "they got another match",
};

/** What a text shows in as long as it is not in a language. English goes before every
 * other one, and without it, that depends on the work. */
const meanwhile = (language: string) =>
  language === "en" ? "in the language that they have" : "in English";

const curatorWaits: Record<CuratorWaitsFor, string> = {
  "no-model": "It goes on once a model is connected again.",
  "no-answer": "It waits, because the model does not answer.",
  paused: "It waits, because the Curator is paused.",
};

/** Below the choice of the language in Settings, for who has works from before a switch. */
export const en = {
  /** The heading. The language is a code. */
  lacking: (works: number, language: string) =>
    `The texts of ${counted(works, WORKS)} are not in ${languageName(language)} yet.`,
  /** The heading when the works lack nothing themselves. */
  namesLacking: (language: string) =>
    `Some names in your lists are not in ${languageName(language)} yet.`,
  /** Below that. */
  namesUntil: (language: string) =>
    `You see them ${meanwhile(language)} until the Curator translates them.`,
  /** With a model, below the heading about works. */
  worksUntil: (language: string) =>
    `You see them ${meanwhile(language)} until the Curator translates them. Titles and artists come first.`,
  /** How long it takes, or null while nobody knows. */
  takes: (seconds: number | null, language: string) =>
    `${seconds === null ? "It runs in the background." : `It takes ${about(seconds)}, in the background.`} AI images and other pictures are left out, and new art is in ${languageName(language)} right away.`,
  translate: (language: string) =>
    `Translate them to ${languageName(language)}`,
  /** Without a model, while the sources can still be asked for something. */
  sourcesKnow: (language: string) =>
    `Your sources know the titles and artists of many works in ${languageName(language)}. Descriptions stay ${meanwhile(language)}, because only the Curator can translate them.`,
  /** Once they told all that they know. */
  sourcesTold: (language: string) =>
    `Titles and descriptions that your sources do not have in ${languageName(language)} stay ${meanwhile(language)}, until the Curator translates them.`,
  unanswered: (works: number, source: string) =>
    `${counted(works, WORKS)} still ${plural(works, { one: "lacks", other: "lack" })} a name, because ${named(source)} did not answer.`,
  fetch: "Fetch titles and artists",
  connect: "Connect a model",
  /** The heading while works wait without an order, and nothing else does. */
  byItself: (works: number) =>
    `The Curator translates ${counted(works, WORKS)} again, because ${plural(works, GOT_ANOTHER)}.`,
  /** Below that, with the languages. */
  byItselfTo: (languages: string[]) =>
    `To ${all(languages.map(languageName))}, after everything else that waits.`,
  /** The same after an order that runs. */
  nextByItself: (works: number) =>
    `After that, it translates ${counted(works, WORKS)} again, because ${plural(works, GOT_ANOTHER)}.`,
  /** Once nothing is missing, for who had works translated. */
  allDone: (language: string) => `Everything is in ${languageName(language)}.`,
  /** Below that, with a model. */
  betterModel:
    "For when you connected a better model. It replaces only what the Curator translated.",
  translateAgain: "Translate again",
  /** With the Curator's model, once one is connected after an order without one. */
  rest: {
    title: (language: string): string =>
      language === "en"
        ? "These works have their titles, but their descriptions are still in another language."
        : "These works have their titles, but their descriptions are still in English.",
    canDo: "Your model can translate the rest.",
    /** When only names in the lists are left, below the heading for those. */
    canDoNames: "Your model can translate them.",
    translate: (language: string) => `Translate to ${languageName(language)}`,
  },
  /** The heading while the Curator translates, in the language that Artwall is in. */
  translating: (language: string) =>
    `The Curator is translating to ${languageName(language)}.`,
  /** After switching back. */
  stillTranslating: (language: string) =>
    `The Curator is still translating to ${languageName(language)}.`,
  untilStopped: (language: string) =>
    `It goes on in ${languageName(language)}, until you stop it.`,
  curatorWaits,
  openCurator: "Open the Curator",
  stopTranslating: "Stop translating",
  /** The heading while only the sources are asked, also after a switch to another
   * language. */
  fetching: (language: string) =>
    `Artwall is fetching titles and artists in ${languageName(language)}.`,
  done: (done: number, works: number) =>
    `${number(done)} of ${counted(works, WORKS)} ${plural(works, ARE)} done.`,
  /** In place of that, for an order of names alone. */
  namesDone: (done: number, names: number) =>
    `${number(done)} of ${counted(names, { one: "name", other: "names" })} ${plural(names, ARE)} done.`,
  /** Below that, when the sources of the works that are left were switched off. */
  waits: (sources: string[]) =>
    `It goes on once ${all(sources.map(named))} ${plural(sources.length, ARE)} switched on again.`,
  /** An order in another language that waits for the first one. */
  next: (language: string) =>
    `After that, it fetches those in ${languageName(language)}.`,
  nextTranslated: (language: string) =>
    `After that, it goes on in ${languageName(language)}.`,
  /** Stops all of it, also what waits. */
  stop: "Stop",
  notStarted: (why: string) =>
    `The titles and artists could not be fetched. ${why}`,
  notTranslated: (why: string) =>
    `The translation could not be started. ${why}`,
  notStopped: (why: string) => `It could not be stopped. ${why}`,
};
