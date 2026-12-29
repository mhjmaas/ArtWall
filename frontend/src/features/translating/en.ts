import { named } from "@/lib/language/sources/en";
import { english } from "@/lib/language/writing";

const { all, counted, languageName, number, plural } = english;

const WORKS = { one: "work", other: "works" };

/** What a text shows in as long as it is not in a language. English goes before every
 * other one, and without it, that depends on the work. */
const meanwhile = (language: string) =>
  language === "en" ? "in the language that they have" : "in English";

/** Below the choice of the language in Settings, for who has works from before a switch. */
export const en = {
  /** The heading. The language is a code. */
  lacking: (works: number, language: string) =>
    `The texts of ${counted(works, WORKS)} are not in ${languageName(language)} yet.`,
  /** While the sources can still be asked for something. */
  sourcesKnow: (language: string) =>
    `Your sources know the titles and artists of many works in ${languageName(language)}. Descriptions stay ${meanwhile(language)}, because only the Curator can translate them.`,
  /** Once they told all that they know. */
  sourcesTold: (language: string) =>
    `Titles and descriptions that your sources do not have in ${languageName(language)} stay ${meanwhile(language)}, until the Curator translates them.`,
  unanswered: (works: number, source: string) =>
    `${counted(works, WORKS)} still ${plural(works, { one: "lacks", other: "lack" })} a name, because ${named(source)} did not answer.`,
  fetch: "Fetch titles and artists",
  connect: "Connect a model",
  /** The heading while it runs, also after a switch to another language. */
  fetching: (language: string) =>
    `Artwall is fetching titles and artists in ${languageName(language)}.`,
  done: (done: number, works: number) =>
    `${number(done)} of ${counted(works, WORKS)} ${plural(works, { one: "is", other: "are" })} done.`,
  /** Below that, when the sources of the works that are left were switched off. */
  waits: (sources: string[]) =>
    `It goes on once ${all(sources.map(named))} ${plural(sources.length, { one: "is", other: "are" })} switched on again.`,
  /** An order in another language that waits for the first one. */
  next: (language: string) =>
    `After that, it fetches those in ${languageName(language)}.`,
  /** Stops all of it, also what waits. */
  stop: "Stop",
  notStarted: (why: string) =>
    `The titles and artists could not be fetched. ${why}`,
  notStopped: (why: string) => `It could not be stopped. ${why}`,
};
