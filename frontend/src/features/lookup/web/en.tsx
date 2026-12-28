import type { ReactNode } from "react";
import { english } from "@/lib/language/writing";
import type { Engine, WebSearch } from "./api";

const { dayAndMonth, number, plural } = english;

const times = (count: number) =>
  plural(count, { one: "1 time", other: `${number(count)} times` });

const services: Record<Engine, string> = {
  tavily: "Tavily",
  searxng: "your SearXNG",
};

export const en = {
  title: "Web search",
  use: "Use web search",
  add: "Add web search",
  notLoaded: (why: string) => `Web search could not be loaded. ${why}`,
  notSwitched: (why: string) => `Web search could not be switched. ${why}`,
  /** What a user may want to know before opening it. Null while it is not set up. */
  note: (engine: Engine | null) =>
    engine
      ? `With ${services[engine]}, only for the Curator`
      : "For works that no source has",
  /** The same in the first-time setup. */
  noteInSetup: (engine: Engine | null) =>
    engine
      ? `For works that no source has. Uses ${services[engine]}`
      : "For works that no source has, such as sketches. Off until you add it",
  about:
    "Only for the Curator, and off until you set it up. When none of your sources has a work, it searches the web, reads the pages it finds, and compares their pictures with yours. That helps most with sketches and prints that no museum shows.",
  /** Which service searches, and the key or the address that it needs. */
  connection: {
    choose: "Which search to use",
    engines: {
      tavily: "Tavily",
      searxng: "Your own SearXNG",
    },
    signUp:
      "Sign up at Tavily, which is free and asks for no card, and copy your API key.",
    /** A link. Only a screen reader tells the rest. */
    getKey: (
      unseen: (words: string) => ReactNode,
    ) => (
      <>
        Get your key
        {unseen(", opens in a new tab")}
      </>
    ),
    paste: "Paste it here.",
    aboutSearxng:
      "SearXNG is a search engine that you run yourself. It costs nothing and needs no key.",
    credential: { tavily: "API key", searxng: "Address" },
    keyStored: "A key is stored",
    remove: {
      tavily: "Remove the stored key",
      searxng: "Remove the stored address",
    },
    notRemoved: (why: string) => `It could not be removed. ${why}`,
    /** What leaves the user's home. */
    sends: {
      tavily:
        "Words such as the artist and the title go to Tavily. Your pictures never do.",
      searxng:
        "Words such as the artist and the title go to the search engines that your SearXNG asks. Your pictures never do.",
    },
  },
  /** How it is with the key or the address. */
  state: {
    none: {
      tavily: {
        title: "No key yet",
        more: "Artwall checks it as soon as it is here. It stays on your Artwall server.",
      },
      searxng: {
        title: "No address yet",
        more: "Artwall tries it as soon as it is here.",
      },
    },
    checking: {
      tavily: {
        title: "Checking your key…",
        more: "This uses none of your searches.",
      },
      searxng: {
        title: "Trying the address…",
        more: "Looking for SearXNG there.",
      },
    },
    refused: {
      title: "Tavily does not accept this key",
      more: "Copy it again. It starts with tvly-.",
    },
    notJson: {
      title: "SearXNG answers, but not in a form Artwall can read",
      more: "Add json under formats in its settings.yml, then restart it.",
    },
    nothingThere: {
      title: "Nothing answers at this address",
      more: "Check it, and whether SearXNG is on.",
    },
    notChecked: {
      tavily: "The key is not checked yet",
      searxng: "The address is not checked yet",
    },
    works: {
      tavily: "Your key works",
      searxng: "Your SearXNG answers",
    },
    /** How often it may search. */
    limits: ({ per_work, per_month }: WebSearch) =>
      per_month === null
        ? `When no source has a work, the Curator may search ${times(per_work)} for it.`
        : `When no source has a work, the Curator may search ${times(per_work)} for it, and ${times(per_month)} a month.`,
  },
  limits: {
    title: "How much it may search",
    perWork: "Searches for one work",
    perMonth: "Searches in a month",
    none: "No limit",
    /** What was searched this month. */
    used: ({ used_this_month: used, starts_again: day }: WebSearch) =>
      `${number(used)} used this month, counted by Artwall. It starts again on ${dayAndMonth(day)}.`,
    /** What the service allows. */
    free: {
      tavily: "Tavily gives 1,000 a month for free.",
      searxng:
        "Your own SearXNG has no limit. The search engines behind it do, so Artwall leaves a few seconds between searches.",
    },
  },
  test: {
    title: "Try it",
    words: "Words to search for",
    run: "Test search",
    running: "Testing…",
    counts: "A test counts as one search.",
    credentialFirst: {
      tavily: "Enter your key first.",
      searxng: "Enter the address first.",
    },
    failed: (why: string) => `The test could not run. ${why}`,
  },
};
