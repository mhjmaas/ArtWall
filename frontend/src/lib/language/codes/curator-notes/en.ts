import type { WordsOf } from "@/lib/language/codes/list";
import { english, withFullStop } from "@/lib/language/writing";

const { all } = english;

const AGAIN = "so this work is worth curating again.";

/** What Artwall tells below the Curator's notes. */
export const curatorNotes: WordsOf<"curator-notes"> = {
  "match-without-picture": ({ source }) =>
    `Match not confirmed: ${source} gave no picture to compare.`,
  "match-not-recognized": ({ source }) =>
    `Match not confirmed: Artwall did not recognize your work in the picture from ${source}.`,
  "match-not-compared": ({ source }) =>
    `Match not confirmed: Artwall did not compare your work with the picture from ${source}.`,
  "curator-saw-both-pictures":
    "The Curator looked at both pictures and found it the same.",
  "curator-saw-not-both-pictures":
    "The Curator did not look at both pictures.",
  "title-of-one-website": ({ site }) =>
    `Match not confirmed: only ${site} gives this title.`,
  "earlier-details-not-confirmed":
    "A picture confirmed this match, but not the details that stay from an earlier one.",
  "earlier-match-not-confirmed":
    "The match from before stays, and is still not confirmed.",
  "file-calls-it-otherwise": ({ own, other }) =>
    `The file calls it “${own}”, but the picture is “${other}”.`,
  "file-title-not-full": ({ own, other }) =>
    `The file calls it “${own}”, and its full title is “${other}”.`,
  "only-artwall-compared":
    "Artwall’s comparison of the pictures confirmed it; the Curator did not see them.",
  "curator-disagrees": ({ source, why }) =>
    `Artwall recognized the work in a picture from ${source}, but the Curator disagrees: ${withFullStop(why)}`,
  "curator-disagrees-without-reason": ({ source }) =>
    `Artwall recognized the work in a picture from ${source}, but the Curator found no clear match and gave no reason.`,
  "sources-silent": ({ sources }) => `${all(sources)} did not answer, ${AGAIN}`,
  "many-sources-silent": ({ sources }) =>
    `${all([...sources, "others"])} did not answer, ${AGAIN}`,
  "web-searches-were-spent": `The web searches for this month were used up, ${AGAIN}`,
  "no-style-fits": ({ why }) => `No style: ${withFullStop(why)}`,
};

/** Why the Curator gave up on a work, below its notes too. */
export const curatorGaveUp: WordsOf<"curator-gave-up"> = {
  "gave-up-after-time": "The Curator took too long on this work three times.",
  "gave-up-after-requests":
    "The Curator needed too many steps for this work three times.",
  "gave-up-after-answers":
    "The Curator’s answers about this work could not be used, three times.",
  "gave-up-after-errors": "Something went wrong with this work three times.",
};
