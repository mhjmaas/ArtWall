import type { ReactNode } from "react";
import { english } from "@/lib/language/writing";
import type { Part, QueueState } from "@/features/curator/queueApi";
import { en as translating } from "@/features/curator/language/translating/en";
import { about } from "@/lib/language/time/en";

const { clockTime, counted, dayAndMonth, languageName, number, plural } =
  english;

const WORKS = { one: "work", other: "works" };
const works = (count: number) => counted(count, WORKS);
const worksOfArt = (count: number) =>
  counted(count, { one: "work of art", other: "works of art" });

const headings: Record<QueueState, string> = {
  "no-model": "The Curator has no model yet",
  "not-started": "The Curator has not started yet",
  working: "The Curator is working",
  pausing: "The Curator is pausing",
  paused: "The Curator is paused",
  lost: "The model does not answer",
  done: "Everything is curated",
};

const parts: Record<Part, { name: string; detail?: string }> = {
  details: {
    name: "Details from your sources",
    detail: "Title, artist, year and description",
  },
  style: { name: "Style" },
  tags: { name: "Tags" },
  collections: { name: "Collections" },
};

const LOST =
  "Artwall tries again every minute. The queue is safe, and nothing is skipped.";

export const en = {
  /** While it translates, and once it did. */
  translating,
  headings,
  /** What the heading says more. */
  more: {
    working: (left: number, eachWork: number) => {
      const time = about(left);
      const start = `${time[0].toUpperCase()}${time.slice(1)} left`;
      return `${start}, at ${counted(eachWork, { one: "second", other: "seconds" })} a work`;
    },
    workingOut: "It works out how long this takes from the first works.",
    pausing: "It finishes the works it is busy with, then stops.",
    paused: "It goes on where it stopped.",
    lost: LOST,
    done: "New art joins the queue by itself.",
    notStarted: (count: number) =>
      `It works through ${works(count)} of art in the background, folder by folder.`,
  },
  notDone: (why: string) => `The Curator could not do that. ${why}`,
  /** The Curator's own page. */
  page: {
    notLoaded: "The Curator could not be loaded",
    noModel: {
      title: "The Curator has no model yet",
      text: "Everything else in Artwall works without it. Connect a model, and the Curator names your art, finds its style and sorts it into your collections.",
      connect: "Connect a model",
    },
    newArt: "New art is curated when it is added.",
    meanwhile: "You can use the wall meanwhile.",
    model: "Curator’s model",
    curateAgain: "Curate again",
  },
  actions: {
    start: "Start curating",
    pause: "Pause",
    continue: "Continue",
    tryAgainNow: "Try again now",
  },
  now: {
    name: "What the Curator looks at",
    /** Above the work that it is at, for some whole minutes. */
    lookingAt: (minutes: number) => {
      if (minutes < 1) {
        return "Now looking at";
      }
      return minutes === 1
        ? "Now looking at, for a minute"
        : `Now looking at, for ${number(minutes)} minutes`;
    },
    last: "Last one",
    next: "Next",
    stoppedAt: "Stopped at",
    others: (count: number) => `and ${number(count)} more at the same time`,
    alsoAtWork: "Also at work",
    steps: "Latest steps",
    starting: "Starting",
    thinking: "Thinking about what to do next",
    compared: (done: number, of: number) =>
      `${number(done)} of ${number(of)} pictures compared`,
    pictures: (done: number, of: number) =>
      `${number(done)} of ${number(of)} pictures.`,
    whyPictures:
      "No search found a clear match, so the Curator looks for the picture itself. That can take a few minutes.",
  },
  progress: {
    name: "How far the Curator is",
    share: (percent: number) => `${number(percent)} percent done`,
    done: (
      done: number,
      of: number,
      small: (words: string) => ReactNode,
    ): ReactNode => (
      <>
        {number(done)} {small(`of ${number(of)} works`)}
      </>
    ),
    doneOf: (done: number, of: number) => `${number(done)} of ${works(of)}`,
    wikiArt: {
      who: (count: number) =>
        `${works(count)} ${count === 1 ? "waits" : "wait"} for WikiArt.`,
      why: (perHour: number, againAt: number, others: boolean) => {
        const waits = `It answers ${number(perHour)} times an hour, and Artwall tries again at ${clockTime(againAt)}.`;
        return others
          ? `${waits} The Curator does other works meanwhile.`
          : waits;
      },
    },
    web: {
      spent: "The web searches for this month are used up.",
      until: (day: string) =>
        `The Curator goes on without them until ${dayAndMonth(day)}. You can allow more under Metadata sources.`,
    },
    everythingAgain: "Curate everything again",
    justDone: "Just done",
    curated: "Curated",
    unmatched: (
      notes: string | null,
      /** Marks their language. */
      show: (notes: string) => ReactNode,
    ): ReactNode =>
      notes ? <>Unable to match: {show(notes)}</> : "Unable to match",
  },
  menu: {
    noModel: "No model connected yet",
    notStarted: "Not started yet",
    working: (left: number | null) => {
      if (left === null) {
        return "Working";
      }
      return `Working, ${about(left)} left`;
    },
    pausing: "Pausing, after the works it is busy with",
    paused: "Paused",
    done: (model: string) => `Up to date, with ${model}`,
  },
  /** On the ledge of the wall. */
  chip: {
    curating: (percent: number) => `Curating, ${number(percent)}%`,
    paused: "Curator paused",
    stopped: "Curator stopped",
    open: "Open the Curator",
  },
  /** Asking to curate works again. */
  again: {
    name: "Curate works",
    these: (count: number) =>
      count === 1 ? "Curate this work" : `Curate these ${works(count)}`,
    all: (art: number) => `Curate all ${worksOfArt(art)}`,
    notCounted: (why: string) => `The works could not be counted. ${why}`,
    notAdded: (why: string) => `The works could not be added. ${why}`,
    whatToLookAt: "What should the Curator look at?",
    partsName: "What to look at",
    parts,
    how: "How",
    onlyMissing: "Only what is missing",
    everything: "All of it again",
    checked: {
      name: "Also works I checked",
      included: "Your own values in them still stay.",
      leftOut: (count: number) =>
        `${works(count)} ${count === 1 ? "is" : "are"} left out.`,
    },
    stays:
      "Only art is curated. What you filled in yourself never changes, and a work keeps its details when nothing better is found.",
    /** Above the choices, when some of the works lack something in the language of
     * Artwall. */
    translate: {
      lacking: (works: number, language: string) =>
        `${number(works)} of these ${plural(works, { one: "is", other: "are" })} not in ${languageName(language)} yet.`,
      only: "Only translate them",
      /** For the only work that is there. */
      lackingAlone: (language: string) =>
        `This work is not in ${languageName(language)} yet.`,
      onlyIt: "Only translate it",
      nothingLeft: "Nothing of these is left to translate.",
      notOrdered: (why: string) => `The works could not be translated. ${why}`,
    },
    chooseParts: "Choose what the Curator should look at.",
    noArt: "There is no art here to curate.",
    looksAgain: (art: number) =>
      `The Curator will look at ${worksOfArt(art)} again. It replaces what came from your files, your sources, or itself, but only with something better.`,
    fillsIn: (art: number) =>
      `The Curator will fill in what is missing in ${worksOfArt(art)}.`,
    add: "Add to the queue",
  },
  /** After the user marked folders with more art. */
  newArt: {
    ask: (count: number) =>
      `Curate ${counted(count, { one: "more work", other: "more works" })}?`,
    why: "The Curator has not looked at them yet.",
    notAdded: (why: string) => `They could not be added. ${why}`,
    curate: "Curate them",
    notNow: "Not now",
  },
  /** The first works, in the first-time setup. */
  trying: {
    works: "The works it tries",
    done: (
      done: number,
      of: number,
      small: (words: string) => ReactNode,
    ): ReactNode => (
      <>
        {number(done)} {small(`of ${works(of)} done`)}
      </>
    ),
    /** Of a picture, for screen readers. */
    work: {
      now: (title: string) => `${title}, now`,
      waiting: (title: string) => `${title}, waiting`,
      done: (title: string) => `${title}, done`,
    },
    curated: (style: string | null) =>
      style ? `Curated. Style: ${style}` : "Curated",
    lost: `${LOST} Check whether the computer with the model is on.`,
    noModel: "Change the setup to connect one.",
  },
};
