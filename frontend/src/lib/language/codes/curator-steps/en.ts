import type { WordsOf } from "@/lib/language/codes/list";
import { english } from "@/lib/language/writing";

const { all, counted, number } = english;

const WORKS = { one: "work", other: "works" };

/** What the Curator does right now. */
export const curatorNow: WordsOf<"curator-now"> = {
  "testing-model": "Testing the model before its first work",
  "reading-details": "Reading the file name and details",
  "looking-at-picture": "Looking at your picture",
  "looking-at-result": ({ title, source }) =>
    `Looking at the picture of “${title}” from ${source}`,
  "looking-at-untitled-result": ({ source }) =>
    `Looking at the picture of “a result” from ${source}`,
  "searching-source": ({ source, words }) =>
    `Searching ${source} for “${words}”`,
  "searching-sources": ({ words }) => `Searching the sources for “${words}”`,
  "comparing-with-source": ({ source }) =>
    `Comparing your picture with what ${source} found`,
  "comparing-with-web": "Comparing your picture with what is on the web",
  "comparing-with-artist": ({ artist }) =>
    `Comparing your picture with works by ${artist}`,
  "looking-up-artist": ({ artist }) => `Looking up the works by ${artist}`,
  "reading-about": ({ title }) =>
    `Reading about “${title}” in Wikipedia`,
  "reading-about-untitled": "Reading about “a result” in Wikipedia",
  "searching-web": ({ words }) => `Searching the web for “${words}”`,
  "reading-page": ({ site }) => `Reading a page on ${site}`,
  "looking-through-folders": "Looking through the art folders",
  "looking-through-art": "Looking through your art",
  "looking-for-art": ({ words }) => `Looking for “${words}” in your art`,
  "reading-lists": "Reading the lists",
  "saving-details": "Saving the details",
};

/** The texts of a work, by the names that the Curator’s tool has for them. */
const TEXTS: Partial<Record<string, string>> = {
  title: "the title",
  description: "the description",
  notes: "its notes",
  reasons: "its reasons",
};

const found = (works: number) =>
  works === 0 ? "Found no work" : `Found ${counted(works, WORKS)}`;

const compared = (others: number) =>
  `Compared the picture with ${counted(others, { one: "other", other: "others" })}`;

/** Names as a step from a release has them, with a comma before the last of three, which
 * `all` of writing.ts leaves out. */
const listed = (names: string[]) =>
  names.length < 3
    ? names.join(" and ")
    : `${names.slice(0, -1).join(", ")}, and ${names.at(-1)}`;

/** What the Curator did, under "What it did". */
export const curatorSteps: WordsOf<"curator-steps"> = {
  "folders-looked-through": "Looked through the art folders",
  "works-found": ({ works }) => found(works),
  "works-found-for": ({ works, words }) => `${found(works)} for “${words}”`,
  "lists-read": "Read the lists",
  "details-read": ({ title }) => `Read the details of “${title}”`,
  "untitled-details-read": "Read the details of a work without a title",
  "picture-looked-at": ({ title }) =>
    `Looked at the picture of “${title}”`,
  "untitled-looked-at": "Looked at the picture of a work without a title",
  "result-looked-at": ({ title, source }) =>
    `Looked at the picture of “${title}” from ${source}`,
  "untitled-result-looked-at": ({ source }) =>
    `Looked at the picture of “a result” from ${source}`,
  "source-searched": ({ source, words }) =>
    `Searched ${source} for “${words}”`,
  "work-recognized": ({ source }) =>
    `Recognized the work in a picture from ${source}`,
  "artist-looked-through": ({ works, artist, source }) =>
    `Looked through ${counted(works, WORKS)} by ${artist} in ${source}`,
  "artist-without-works": ({ artist, source }) =>
    `Found no works by ${artist} in ${source}`,
  "no-source-lists-artist": ({ artist }) =>
    `Found no source that lists works by ${artist}`,
  "pictures-compared": ({ others }) => compared(others),
  "pictures-compared-in-part": ({ others, left }) =>
    `${compared(others)}, with ${number(left)} left`,
  "pictures-compared-and-recognized": ({ others }) =>
    `${compared(others)}, and recognized the work`,
  "pictures-compared-and-close": ({ others }) =>
    `${compared(others)}, and found one that is very close`,
  "read-about": ({ title, source }) =>
    `Read about “${title}” in ${source}`,
  "read-about-untitled": ({ source }) =>
    `Read about “a result” in ${source}`,
  "nothing-more-about": ({ title }) =>
    `Found nothing more about “${title}” in Wikipedia`,
  "nothing-more-about-untitled":
    "Found nothing more about “a result” in Wikipedia",
  "description-looked-for": ({ title }) =>
    `Looked for a description of “${title}” in WikiArt`,
  "no-description-found": ({ title }) =>
    `Found no description of “${title}” in WikiArt`,
  "no-other-source": ({ source }) =>
    `Found no other source than ${source} to search`,
  "web-searched": ({ words }) => `Searched the web for “${words}”`,
  "work-recognized-on-web": ({ sites }) =>
    sites.length === 1
      ? `Recognized the work in a picture on ${all(sites)}`
      : `Recognized the work in pictures on ${all(sites)}`,
  "page-read": ({ site }) => `Read a page on ${site}`,
  "facts-taken": ({ taken }) =>
    `Took ${listed(taken.map(({ facts, site }) => `the ${listed(facts)} from ${site}`))}`,
  "details-saved": ({ title }) => `Saved the details of “${title}”`,
  "untitled-details-saved": "Saved the details of a work without a title",
  "work-waits-for-wikiart": ({ title }) =>
    `Saved nothing yet: “${title}” waits until WikiArt can be asked again`,
  "untitled-waits-for-wikiart":
    "Saved nothing yet: a work without a title waits until WikiArt can be asked again",
  "goes-on-without-wikiart":
    "Goes on without WikiArt: WikiArt was asked as often as it allows in an hour.",
  "pictures-switched-off":
    "Works without pictures, because “Show it the pictures” is off",
  "pictures-missed-in-test":
    "Works without pictures, because the model did not pass “It can see pictures”",
  "pictures-not-tested":
    "Works without pictures, because the model could not be tested",
  "texts-translated": ({ parts }) =>
    `Translated ${all(parts.map((part) => TEXTS[part] ?? part))}`,
  "names-translated": "Translated names",
  "translation-refused":
    "The translation did not pass Artwall’s check, so the Curator corrects it",
  "lists-suggested": ({ styles, tags, collections }) =>
    `Suggested ${all([
      counted(styles, { one: "style", other: "styles" }),
      counted(tags, { one: "tag", other: "tags" }),
      counted(collections, { one: "collection", other: "collections" }),
    ])}`,
};
