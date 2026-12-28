import type { ReactNode } from "react";
import { english } from "@/lib/language/writing";
import type { StepWords } from "./stepWords";

const { counted, number } = english;

const works = { one: "work", other: "works" };

/** The works of art that the Curator tries, or the only one. */
const tried = (count: number) =>
  count === 1 ? "your work of art" : counted(count, works);

// Where the art is comes from how Artwall was installed (ART_ROOT).
const CHOSEN_ELSEWHERE =
  "Your art folder is chosen where Artwall is installed, not here.";
const FILE_HANDLING =
  "Artwall does not change or move your files while scanning or editing details. You can explicitly delete a whole work from the app.";

const ASKS_LANGUAGE = "Which language do you want?";
const LANGUAGE_LATER = "You can change it later in Settings.";

/** What each step asks, beside its panel. */
const steps = {
  language: {
    found: { question: ASKS_LANGUAGE, text: LANGUAGE_LATER },
    /** When Artwall started in the language of Home Assistant for that reason, and is
     * still in it. So the language that it names is always that of the page. */
    asHomeAssistant: {
      question: ASKS_LANGUAGE,
      text: "Home Assistant is in English, so Artwall starts in it too.",
      note: LANGUAGE_LATER,
    },
  },
  folders: {
    empty: {
      question: "Your art folder is empty",
      text: "That is fine. Add your first picture now, or go on and add art later.",
      more: CHOSEN_ELSEWHERE,
      note: FILE_HANDLING,
    },
    firstPicture: (inFolder: boolean) => ({
      question: "Your first picture hangs",
      text: inFolder
        ? "Its folder is marked, as you said while adding it. You can change that here, or add another picture."
        : "You can change what it is on its own page, or add another picture.",
      note: FILE_HANDLING,
    }),
    question: "Which folders hold art?",
    scanning:
      "Artwall is looking through your art folder. Once it is done, you mark the folders with art, or the whole library at once.",
    /** Null until it is known how many. */
    found: (pictures: number | null) =>
      `Artwall found ${pictures === null ? "your" : number(pictures)} pictures. Mark the folders with art, or the whole library at once.`,
    more: "Everything else counts as other. It hangs on your wall too, but the Curator never looks at it.",
    note: `${CHOSEN_ELSEWHERE} ${FILE_HANDLING}`,
  },
  frame: {
    connected: {
      question: "Your Frame is connected",
      text: "You can now send any work to it, straight from its page.",
      more: "You can change its address or add another Frame later, in Settings.",
    },
    none: {
      question: "Do you have a Frame TV?",
      text: "Connect your Samsung The Frame, and you can send any work to it, straight from its page.",
      more: "You can skip this. Your wall works without a TV, and you can connect one later in Settings.",
    },
  },
  model: {
    question: "Who does the work?",
    text: "The Curator is a language model that you connect. It suggests how to sort your art, looks works up, and fills in what it finds.",
    more: "You can skip this. Artwall works without it, and you can edit and look up details yourself.",
  },
  sources: (hasModel: boolean) => ({
    question: "Where do details come from?",
    text: hasModel
      ? "The Curator looks up titles, artists and years in these sources instead of guessing them. So can you, when you edit a work."
      : "When you edit a work, Artwall can look up its title, artist and year in these sources.",
    more: `WikiArt asks for free keys of your own, and often knows the style of a work too. The others work right away. Wikipedia is mainly there for more accurate descriptions, once a work is found.${hasModel ? " Web search stays off until you add it." : ""}`,
  }),
  lists: (hasModel: boolean) => ({
    question: "How do you want to sort it?",
    text: hasModel
      ? "Let the Curator suggest lists that fit your art, or start with these styles and tags."
      : "Start with these styles and tags, and add your own collections.",
    more: "The Curator chooses only from these lists. A sentence about what belongs in each helps it choose well.",
  }),
  ready: (hasModel: boolean, hasArt: boolean) => ({
    question:
      hasModel && hasArt ? "The Curator can start" : "Your wall is ready",
    text: "You can change all of this later in Settings.",
    note: hasArt
      ? "New art? Add it from the wall, or copy it into your art folder."
      : undefined,
  }),
  /** While the Curator tries a few works. There may be more art after them. */
  trying: (count: number, more: boolean): StepWords => ({
    question: "Watch it work",
    text: more
      ? `The Curator tries ${tried(count)} first, so you can see how it goes about it before it does the rest.`
      : `The Curator looks at ${tried(count)}, and you can see how it goes about it.`,
    points: [
      "It reads the file name and looks at the picture.",
      "It searches your sources, and compares their pictures with yours.",
      "It takes a title, artist and year only from a work it is sure of.",
      "It chooses a style and tags from your lists, and tells you why.",
    ],
    note: "You can leave this page. The Curator goes on, and your files never change.",
  }),
  /** Once it is done with them. */
  tried: (count: number, more: boolean): StepWords => ({
    question: "How did it do?",
    text: `Look at what the Curator did with ${tried(count)}${more ? ", before it does the rest" : ""}.`,
  }),
};

export const en = {
  steps,
  notLoaded: (why: string) => `The setup could not be loaded. ${why}`,
  step: (step: number, count: number) => `Step ${step} of ${count}`,
  tryingCurator: "Trying the Curator",
  back: "Back",
  skip: "Skip for now",
  next: "Next",
  later: "Finish later",
  /** The step with the folders without any art. */
  firstPicture: {
    title: "Start with your first picture",
    fromDevice: {
      title: "From this device",
      text: "A photo or a picture that you have. You can crop it for your Frame, and say what it is.",
    },
    fromFolder: {
      title: "From your art folder",
      text: "Copy your art into it. Artwall notices that by itself, and then you mark the folders here.",
    },
    expected: (strong: (words: string) => ReactNode) => (
      <>
        {strong("Did you expect art here?")} Check that the drive with your art
        is connected before you add anything.
      </>
    ),
  },
  noPictures: "No pictures yet",
  scan: {
    title: "Artwall is looking through your pictures",
    text: "You can mark the folders once it is done. With 80,000 pictures, that takes about 15 minutes.",
    found: (pictures: number, small: (words: string) => ReactNode) => (
      <>
        {number(pictures)} {small("pictures found")}
      </>
    ),
    toFrame: "Connect your Frame meanwhile",
  },
  sources: {
    title: "Sources to search",
    hint: "Searched from top to bottom. You can add others later.",
  },
  /** What the user can do with the Curator's suggestion of the lists. */
  proposal: {
    offer: "Let the Curator suggest lists",
    stop: "Stop, and use the starter lists",
    keep: "Use the starter lists",
  },
  ready: {
    title: "Ready when you are",
    label: "Your setup",
    change: "Change",
    changeOne: (part: string) => `Change ${part}`,
    parts: {
      language: "Language",
      art: "Art",
      frame: "Frame",
      model: "Model",
      lists: "Lists",
      sources: "Sources",
    },
    notConnected: "Not connected",
    works: (count: number) => counted(count, works),
    lists: (styles: number, tags: number, collections: number) =>
      [
        counted(styles, { one: "style", other: "styles" }),
        counted(tags, { one: "tag", other: "tags" }),
        counted(collections, { one: "collection", other: "collections" }),
      ].join(", "),
    sources: (names: string[], hasWebSearch: boolean) =>
      [...names, ...(hasWebSearch ? ["web search"] : [])].join(", ") || "None",
    /** What happens next. */
    next: {
      curatorWaits: "The Curator starts with the first work of art that you add.",
      addPicture: "Add your first picture now, or do it later from the wall.",
      curates:
        "It works in the background, and you can pause it. What you fill in yourself never changes.",
      byHand: "Without a model, you can edit and look up details yourself.",
    },
    toWall: "Go to the wall",
    start: "Start curating",
    tryFirst: (count: number) => `Try ${counted(count, works)} first`,
  },
  tried: {
    goOnWithAll: (count: number) => `Continue with all ${number(count)} works`,
    goOn: "Continue",
    change: "Change the setup",
  },
};
