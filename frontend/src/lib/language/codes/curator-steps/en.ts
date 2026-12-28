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
    `Looking at the picture of ${result(title)} from ${source}`,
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
    `Reading about ${result(title)} in Wikipedia`,
  "searching-web": ({ words }) => `Searching the web for “${words}”`,
  "reading-page": ({ site }) => `Reading a page on ${site}`,
  "looking-through-folders": "Looking through the art folders",
  "looking-through-art": "Looking through your art",
  "looking-for-art": ({ words }) => `Looking for “${words}” in your art`,
  "reading-lists": "Reading the lists",
  "saving-details": "Saving the details",
};

/** A work of art of the user. */
const work = (title: string) =>
  title ? `“${title}”` : "a work without a title";

/** A result of a source, which can have no title. */
const result = (title: string) => `“${title || "a result"}”`;

const found = (works: number) =>
  works === 0 ? "Found no work" : `Found ${counted(works, WORKS)}`;

const compared = (others: number) =>
  `Compared the picture with ${counted(others, { one: "other", other: "others" })}`;

/** Names in a sentence, with a comma before the last of three. */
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
  "details-read": ({ title }) => `Read the details of ${work(title)}`,
  "picture-looked-at": ({ title }) =>
    `Looked at the picture of ${work(title)}`,
  "result-looked-at": ({ title, source }) =>
    `Looked at the picture of ${result(title)} from ${source}`,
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
    `Read about ${result(title)} in ${source}`,
  "nothing-more-about": ({ title }) =>
    `Found nothing more about ${result(title)} in Wikipedia`,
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
  "details-saved": ({ title }) => `Saved the details of ${work(title)}`,
  "work-waits-for-wikiart": ({ title }) =>
    `Saved nothing yet: ${work(title)} waits until WikiArt can be asked again`,
  "goes-on-without-wikiart":
    "Goes on without WikiArt: WikiArt was asked as often as it allows in an hour.",
  "pictures-switched-off":
    "Works without pictures, because “Show it the pictures” is off",
  "pictures-missed-in-test":
    "Works without pictures, because the model did not pass “It can see pictures”",
  "pictures-not-tested":
    "Works without pictures, because the model could not be tested",
  "lists-suggested": ({ styles, tags, collections }) =>
    `Suggested ${all([
      counted(styles, { one: "style", other: "styles" }),
      counted(tags, { one: "tag", other: "tags" }),
      counted(collections, { one: "collection", other: "collections" }),
    ])}`,
};
