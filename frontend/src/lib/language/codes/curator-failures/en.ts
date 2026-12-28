import type { WordsOf } from "@/lib/language/codes/list";
import { english } from "@/lib/language/writing";

const { number } = english;

/** The steps of the Curator that did not work, with why as a sentence of its own. */
export const curatorFailures: WordsOf<"curator-failures"> = {
  "source-not-searched": ({ source, why }) =>
    `Could not search ${source}: ${why}`,
  "sources-not-searched": ({ why }) => `Could not search the sources: ${why}`,
  "works-not-listed": ({ source, why }) =>
    `Could not list works in ${source}: ${why}`,
  "artist-not-listed": ({ why }) =>
    `Could not list an artist’s works: ${why}`,
  "own-picture-not-looked-at": ({ why }) =>
    `Could not look at a picture: ${why}`,
  "result-not-looked-at": ({ why }) =>
    `Could not look at a found picture: ${why}`,
  "pictures-not-compared": ({ why }) => `Could not compare pictures: ${why}`,
  "article-not-read": ({ why }) =>
    `Could not read about this work in Wikipedia: ${why}`,
  "description-not-looked-for": ({ why }) =>
    `Could not look for a description in WikiArt: ${why}`,
  "web-not-searched": ({ why }) => `Could not search the web: ${why}`,
  "page-not-read": ({ why }) => `Could not read a page: ${why}`,
  "asked-for-nothing-there":
    "Asked for something that is not there, and tries another way",
  "details-not-accepted":
    "The details did not pass Artwall’s check, so the Curator corrects them",
  "lists-not-accepted":
    "The suggestion did not pass Artwall’s check, so the Curator corrects it",
  "wikiart-too-early":
    "Wanted to ask WikiArt, which comes after the other sources",
  "wikipedia-too-early":
    "Wanted to ask Wikipedia, which comes after the other sources",
  "web-too-early": "Wanted to search the web, which comes after the sources",
};

const SPENT = "WikiArt was asked as often as it allows in an hour";

/** Why they did not, beside what goes wrong with a source or with web search. */
export const curatorReasons: WordsOf<"curator-reasons"> = {
  "picture-not-readable": "The picture could not be read.",
  "result-without-picture": "This result has no picture.",
  "took-too-long": "It took too long.",
  "no-source-on": "No source is switched on.",
  "no-words": "There are no words to look for.",
  "wikiart-spent": `${SPENT}.`,
  "no-time-for-source": ({ source }) =>
    `There was no time left to ask ${source}.`,
  "no-time-for-web": "There was no time left to wait for an answer.",
  "work-searches-spent": ({ searches }) =>
    searches === 1
      ? "The search for this work is used up. Go on with what you found."
      : `The ${number(searches)} searches for this work are used up. Go on with what you found.`,
  "picture-without-page": "This is a picture without a page.",
  "enough-pages-read": ({ pages }) =>
    `You read ${number(pages)} pages in this task, which is all that you can.`,
  "site-refuses": ({ site }) => `${site} lets Artwall read nothing.`,
  "site-busy": ({ site }) => `${site} is busy.`,
  /** Only in steps from before 0.4.0. */
  "source-off-then": ({ source }) => `${source} is switched off.`,
  "result-of-wikiart":
    "This result is from WikiArt itself, so it has its description already.",
  "result-without-names":
    "This result has no title or no artist to find it by.",
  "wikiart-spent-and-waits": `${SPENT}, so this work waits.`,
  "wikiart-spent-so-save": `${SPENT}. Do not wait for it: save the match with the description that you have, or without one.`,
  "picture-without-page-search-again":
    "This is a picture without a page. Search again for a page that tells about it.",
  "enough-pages-for-work": ({ pages }) =>
    `You read ${number(pages)} pages for this work, which is all that you can. Decide with those.`,
  "go-on-without-web": ({ why }) => `${why} Go on without the web.`,
  "read-another-page": ({ why }) => `${why} Read another page.`,
  "read-another-website": ({ why }) => `${why} Read another website.`,
};
