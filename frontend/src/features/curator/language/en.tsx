import type { ReactNode } from "react";
import { english } from "@/lib/language/writing";
import type { TestLineId } from "@/features/curator/api";

const { counted, dayAndTime, decimal, languageName } = english;

const lines: Record<TestLineId, string> = {
  answers: "It answers",
  tools: "It can look things up and save details",
  long: "It can follow long tasks",
  pictures: "It can see pictures",
  steps: "It can do several steps at once",
};

type Shown = (words: string) => ReactNode;

/** A line of the test. Hidden words tell screen readers whether it passed, and nothing
 * when it was not tried. */
const testLine = (
  name: string,
  passed: boolean | null,
  note: string | null,
  hidden: Shown,
  small: Shown,
): ReactNode => (
  <>
    {passed !== null && <>{hidden(passed ? "Passed:" : "Missed:")} </>}
    {name}
    {note && <> {small(note)}</>}
  </>
);

export const en = {
  /** How Settings and the first-time setup show the model. */
  model: {
    name: "Curator’s model",
    title: "The Curator’s model",
    hint: "On a computer of your own or an online service. It has to work with the OpenAI format.",
    notConnected: "Not connected",
    notLoaded: (why: string) =>
      `The Curator’s model could not be loaded. ${why}`,
    notSaved: (why: string) => `The change could not be saved. ${why}`,
    notRemoved: (why: string) => `The model could not be removed. ${why}`,
    fields: {
      address: "Address",
      key: "API key, if it needs one",
      keyStored: "A key is stored",
      noKey: "No key needed",
      model: "Model",
      modelName: "Name of the model",
    },
    removeKey: "Remove the stored key",
    gone: "The address no longer has this model. Choose another one.",
    /** In the field to choose a model with. */
    choice: {
      none: "Connect first",
      busy: "Looking for models…",
      connected: "Choose a model",
      trouble: "Connect first",
    },
    pictures: {
      name: "Show it the pictures",
      hint: "Better at styles and tags, and at telling similar works apart. A small copy is sent.",
    },
    atOnce: {
      name: "Works at the same time",
      hint: "More is faster, and asks more of the machine that runs the model.",
    },
    sent: (pictures: boolean): string =>
      pictures
        ? "Names, folders and pictures of your art go to this address only. Titles and artists also go to your metadata sources."
        : "Names and folders of your art go to this address only. Titles and artists also go to your metadata sources.",
    remove: "Remove the model",
  },
  /** Whether Artwall is connected to the address of the model. */
  link: {
    none: {
      title: "Not connected yet",
      more: "Enter the address, and the key if it needs one. Artwall then looks up the models.",
    },
    busy: (host: string) => ({
      title: `Connecting to ${host}…`,
      more: "Looking up which models it has.",
    }),
    connected: {
      title: "Connected",
      models: (count: number) =>
        `It has ${counted(count, { one: "model", other: "models" })}.`,
      noList: "It does not say which models it has, so type the name.",
    },
    notLookedUp: "The models could not be looked up",
  },
  test: {
    run: "Test the model",
    running: "Testing the model…",
    about:
      "It tries a few short requests and one long one, with made-up examples. A large model may take a few minutes.",
    notRun: (why: string) => `The test could not be run. ${why}`,
    /** To use it anyway. The reason says enough. */
    notChosen: (why: string) => why,
    ready: "This model is ready for the work",
    notReady: "The Curator will probably not manage with this model",
    /** A line, such as "It answers in 2.3 seconds". Whether it passed is seen in its box,
     * and hidden words tell it to screen readers. The words after its name are small. */
    line: (
      { id, passed }: { id: TestLineId; passed: boolean },
      note: string | null,
      hidden: Shown,
      small: Shown,
    ): ReactNode => testLine(lines[id], passed, note, hidden, small),
    /** The line for the language that Artwall is in, when that is not English. Passed is
     * null when the model was not tried in it. */
    writes: (
      { language, passed }: { language: string; passed: boolean | null },
      note: string | null,
      hidden: Shown,
      small: Shown,
    ): ReactNode =>
      testLine(
        `It can write ${languageName(language)}`,
        passed,
        note,
        hidden,
        small,
      ),
    /** After a switch to this language, beside "It can write Dutch". */
    notTriedIn: (language: string) =>
      `Not tried in ${languageName(language)} yet.`,
    /** Below a made-up text and the model's translation of it. */
    onlyYouCanTell: "Only you can tell whether this reads well.",
    usedAnyway:
      "You chose to use it anyway. This note goes away once a test passes.",
    canUseAnyway:
      "You can still use it. The Curator may then stop with many works unfinished.",
    useAnyway: "Use it anyway",
    /** Why it cannot be tested now. */
    whyNot: {
      noConnection: "There is no connection yet.",
      noAddress: "Enter an address first.",
      connecting: "Waiting for the connection.",
      otherModel: "Choose another model first.",
      noName: "Type the name of the model first.",
      noModel: "Choose a model first.",
    },
  },
  /** How Settings shows the log. */
  log: {
    name: "Curator’s log",
    title: "Curator’s log",
    hint: "Everything the Curator and its model said and did, step by step. It stays on this computer.",
    on: "On, the last 100 tasks",
    off: "Off",
    notLoaded: (why: string) => `The Curator’s log could not be loaded. ${why}`,
    keep: "Keep a detailed log of the last 100 tasks",
    keepIt: "Keep a detailed log",
    whenOn: "Switching it off removes what it kept.",
    whenOff: "Off. Switch it on to find out why the Curator did something.",
    empty: "No tasks yet. What the Curator does next shows here.",
    tasks: "Tasks",
    /** Below the title of a task. What came of it is in English in every language. */
    task: (startedAt: number, result: string, seconds: number) => {
      const whole = Math.round(seconds);
      const took =
        whole < 1
          ? "less than a second"
          : counted(whole, { one: "second", other: "seconds" });
      return `${dayAndTime(startedAt)}, ${result}, ${took}`;
    },
    taskNotLoaded: (why: string) => `This task could not be loaded. ${why}`,
    entries: "What happened",
    seconds: (seconds: number) => `${decimal(seconds)} s`,
  },
};
