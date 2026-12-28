import { opening } from "@/lib/language/sources/en";
import type { ReactNode } from "react";
import { english } from "@/lib/language/writing";
import type { Detail } from "./api";

const { all, number } = english;

const OWN_COLLECTION = "Its own collection, with descriptions";

/** The name of each detail that a result can have. */
const details: Record<Detail, string> = {
  title: "Title",
  artist: "Artist",
  year: "Year",
  style: "Style",
  description: "Description",
  tags: "Tags",
  picture: "Picture",
  link: "Link",
};

/** What the sources that Artwall comes with are good for, by their IDs. */
const goodFor: Partial<Record<string, string>> = {
  wikidata: "Art from museums all over the world",
  "art-institute-of-chicago": OWN_COLLECTION,
  "the-met": "Its own collection",
  "cleveland-museum-of-art": OWN_COLLECTION,
  rijksmuseum: OWN_COLLECTION,
  wikiart: "Well-known artists, with styles",
  wikipedia: "What it says about well-known works",
};

/** The same in the first-time setup, where some have more room. */
const goodForInSetup: typeof goodFor = {
  "art-institute-of-chicago": "Its own collection, often with a description",
  "cleveland-museum-of-art": "Its own collection, often with a description",
  rijksmuseum: "Its own collection, often with a description",
  wikipedia: "Mainly for more accurate descriptions of well-known works",
};

export const en = {
  /** How Settings shows the sources. */
  part: {
    name: "Metadata sources",
    title: "Where details come from",
    hint: "You and the Curator look up titles, artists and years here.",
    /** What stands below its name in the menu, until it is known how many are on. */
    note: "Where details are looked up",
    inUse: (sources: number, web: boolean) => {
      const inUse = sources > 0 ? `${number(sources)} in use` : "None in use";
      return web ? `${inUse}, and web search` : inUse;
    },
  },
  all: "All sources",
  list: "Sources",
  loading: "Loading sources…",
  notLoaded: (why: string) => `The sources could not be loaded. ${why}`,
  /** The entries of the overview, by when Artwall asks them. */
  groups: {
    museums: {
      title: "Museums and open collections",
      line: "Every lookup asks these.",
    },
    last: {
      title: "When those have no match",
      line: "The Curator asks these last.",
    },
    descriptions: { title: "For descriptions", line: "Once a work is found." },
    asking: { title: "Who is asking", line: "Some sources want to know." },
  },
  goodFor,
  goodForInSetup,
  wikiArtInSetup: (hasKey: boolean): string =>
    hasKey
      ? "Well-known artists, with styles. Uses your keys"
      : "Well-known artists, with styles. Needs free keys",
  addedByYou: "Added by you",
  setUp: "Set up",
  use: (source: string) => `Use ${source}`,
  on: "On",
  off: "Off",
  notSwitched: (source: string, why: string) =>
    `${opening(source)} could not be switched. ${why}`,
  /** What a source is, and what Artwall reads there. */
  about: {
    wikiArt:
      "Built in and free, but it asks for two keys of your own. Artwall reads titles, artists, years, styles, tags and descriptions from WikiArt, and keeps a link to the page it used.",
    wikipedia: [
      "Built in and free, and mainly there for more accurate descriptions. Once a work is found in another source, the Curator reads what Wikipedia says about it and writes a short description from that, with a link to the article.",
      "Many well-known works have an article, but most others do not. The Curator searches Wikipedia for a work itself only when no other source has it. Artwall asks Wikipedia no more often than it may ask Wikidata.",
    ],
    rijksmuseum:
      "Built in and free, so there is nothing to set up. Artwall reads titles, artists, years, tags, descriptions and pictures from the museum’s own collection, and keeps a link to the page it used. Many lesser-known works only have a title and description in Dutch.",
    builtIn: (source: string) =>
      `Built in and free, so there is nothing to set up. Artwall knows how to read titles, artists, years, styles and pictures from ${source}, and keeps a link to the page it used.`,
    museum: (hasDescriptions: boolean): string =>
      hasDescriptions
        ? "Free, and without a key. Artwall reads titles, artists, years, descriptions and pictures from the museum’s own collection, and keeps a link to the page it used."
        : "Free, and without a key. Artwall reads titles, artists, years and pictures from the museum’s own collection, and keeps a link to the page it used.",
    yours:
      "You added this one. Artwall searches it with the others, and keeps a link to the page it used.",
    another:
      "Any public API works, without code. Tell Artwall where to search, and which fields hold the title, the artist and so on.",
  },
  /** The settings that tell how Artwall reads a source. */
  reading: {
    title: "How Artwall reads it",
    name: "Name",
    key: "API key, if it needs one",
    searchAddress: "Search address",
    resultsPath: "Results are listed in",
    detailsAddress: "Details address, if separate",
    /** In a field that is empty. */
    empty: {
      name: "The name of the museum",
      detailsAddress: "Same as search",
      detail: "Not provided",
    },
    noKeyNeeded: "No key needed",
    keyStored: "A key is stored",
    removeKey: "Remove the stored key",
    keepKey: "Keep the stored key",
    aboutAddresses:
      "In an address, {query} stands for the words to search for, {id} for the ID of a result, and {key} for the API key. A key without a place there is sent as the header X-Api-Key.",
    fields: "Which of its fields to use",
    details,
    aboutFields:
      "A field, a path such as tags[].term, or an address with fields in it, such as https://museum.example/{image_id}.jpg.",
  },
  /** How often Artwall asks a source. */
  limits: {
    title: "How often Artwall asks",
    perMinute: "Requests per minute",
    atOnce: "At the same time",
    perHour: "Requests per hour",
    restore: "Restore the defaults",
    header: "Extra header, if it asks for one",
    headerExample: "Name, such as AIC-User-Agent",
    headerValue: "Its value",
    aboutHeader:
      "{contact} becomes your contact address, or Artwall’s project page.",
  },
  test: {
    title: "Try it",
    words: "Words to search for",
    run: "Test source",
    running: "Testing…",
    notTried: "Not tried yet. Something in the form is not right.",
    failed: (why: string) => `The test could not run. ${why}`,
  },
  /** Adding, saving, and removing a source of the user's own. */
  own: {
    add: "Add a source",
    addLine: "Any public API, without code",
    title: "New source",
    note: "Its key stays on your Artwall server.",
    saveNew: "Add source",
    save: "Save source",
    added: "Source added.",
    saved: "Source saved.",
    notSaved: (why: string) => `The source could not be saved. ${why}`,
    remove: "Remove this source",
    removed: (source: string) => `${source} removed.`,
    notRemoved: (source: string, why: string) =>
      `${source} could not be removed. ${why}`,
    question: {
      title: (source: string) => `Remove ${source}?`,
      text: (hasKey: boolean): string =>
        hasKey
          ? "Its settings and its key are deleted. Your artworks keep their details."
          : "Its settings are deleted. Your artworks keep their details.",
      keep: "Keep it",
      remove: "Remove",
    },
  },
  /** The address for the sources that ask who is asking. */
  contact: {
    title: "Your contact address",
    about:
      "Some sources want to know who is asking, so that they can reach you when something goes wrong. Without your address, they get the address of Artwall’s project page.",
    address: "Email address, if you like",
    example: "you@example.org",
    loading: "Loading…",
    notGiven: "Not given",
    notLoadedShort: "Could not be loaded",
    notLoaded: (why: string) =>
      `The contact address could not be loaded. ${why}`,
    saved: "Contact address saved.",
    removed: "Contact address removed.",
    receivers: "Who receives it",
    received: (sources: string[]) =>
      sources.length > 0 ? `${all(sources)}.` : "No source receives it now.",
  },
  /** The two keys of WikiArt. */
  keys: {
    add: "Add WikiArt",
    signUp:
      "Sign up at WikiArt, which is free, and open the page with your keys.",
    /** A link. Only a screen reader tells the rest. */
    get: (
      unseen: (words: string) => ReactNode,
    ) => (
      <>
        Get your keys
        {unseen(", opens in a new tab")}
      </>
    ),
    copy: "Copy both keys to here.",
    access: "Access code",
    secret: "Secret code",
    stored: "A key is stored",
    remove: "Remove the stored keys",
    checking: { title: "Checking your keys…", more: "Signing in at WikiArt." },
    accepted: "Your keys work",
    keysStored: "Your keys are stored",
    refused: {
      title: "WikiArt does not accept these keys",
      more: "Copy both again. It is easy to miss the first or last letter.",
    },
    notChecked: "The keys are not checked yet",
    notRemoved: (why: string) => `The keys could not be removed. ${why}`,
    none: {
      title: "No keys yet",
      more: "Artwall checks them as soon as both are here. They stay on your Artwall server.",
    },
    half: {
      title: "Enter both keys",
      more: "Artwall checks them as soon as both are here. Until then, it uses the stored ones.",
    },
    limits: (perHour: number, hasCurator: boolean) => {
      const often = `WikiArt answers ${number(perHour)} times an hour, for free.`;
      return hasCurator
        ? `${often} The Curator asks it when the other sources have no match.`
        : often;
    },
  },
};
