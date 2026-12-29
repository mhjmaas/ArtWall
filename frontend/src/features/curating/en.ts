import { english } from "@/lib/language/writing";
import type { OriginField } from "./originField";

const { counted, languageName, number } = english;

const works = (count: number) =>
  counted(count, { one: "work", other: "works" });

const FIELDS: Record<OriginField, string> = {
  title: "title",
  artist: "artist",
  year: "year",
  style: "style",
  description: "description",
  tags: "tags",
  collections: "collections",
};

export const en = {
  notes: {
    /** On the label, beside the curation status. */
    button: "Curator’s notes",
    name: "Curator’s notes",
    /** What they say when the Curator wrote none. */
    without: {
      notArt: "The Curator only looks at art, so it leaves this work alone.",
      waiting:
        "The Curator has not looked at this work yet. It is in the queue.",
      checkedByYou:
        "You changed or confirmed these details. The Curator never changes what you filled in.",
      notCurated: "The Curator has not looked at this work yet.",
    },
    considered: (count: number) => `It considered ${works(count)}`,
    untitled: "Untitled",
    whatItDid: "What it did",
    openOn: (source: string) => `Open on ${source}`,
    lookItUp: "Look it up yourself",
    waiting: "Waiting in the queue",
    curateAgain: "Curate again",
    /** With its latest step, if there is one. */
    looking: (step: string | null) =>
      step
        ? `The Curator is looking at this work… ${step}`
        : "The Curator is looking at this work…",
    notStarted: (why: string) => `The Curator could not start. ${why}`,
    /** For a work that lacks something in the language of Artwall, given as a code. */
    translate: (language: string) => `Translate to ${languageName(language)}`,
    /** In the place of that, after pressing it. */
    waitsForTranslation: "Waits for its translation",
    notAskedFor: (why: string) =>
      `The translation could not be asked for. ${why}`,
  },
  /** Who gave the values of a work, and which. */
  origins: {
    who: { file: "Your file", user: "You", curator: "Curator" },
    unnamedSource: "A source",
    /** As in "Title, artist, year" and "Description, rewritten from Museum". */
    what: (fields: OriginField[], rewrittenFrom: string | null) => {
      const names = fields.map((field) => FIELDS[field]);
      const what = [
        ...names,
        ...(rewrittenFrom === null ? [] : [`rewritten from ${rewrittenFrom}`]),
      ].join(", ");
      return `${what.charAt(0).toUpperCase()}${what.slice(1)}`;
    },
    /** Both in one line. */
    line: (who: string, what: string) => `${who}: ${what}`,
  },
  /** The works that the Curator tried first. */
  tried: {
    title: (count: number) =>
      count === 1 ? "The first work" : `The first ${works(count)}`,
    summary: (curated: number, unmatched: number) =>
      unmatched
        ? `${number(curated)} curated, ${number(unmatched)} without a match. The Curator waits for you.`
        : `${number(curated)} curated. The Curator waits for you.`,
    works: "The works tried",
    notLoaded: (why: string) => `Some works could not be loaded. ${why}`,
  },
};
