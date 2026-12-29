import type { WordsOf } from "@/lib/language/codes/list";
import { english } from "@/lib/language/writing";

const { counted, timeLimit } = english;

const REQUESTS = { one: "request", other: "requests" };

const UNCHANGED = "Nothing about this work changed.";
const STAY = "Your lists stay as they are.";

/** What came of curating a work, and of suggesting lists. */
export const curatorEndings: WordsOf<"curator-endings"> = {
  curated: "Curated.",
  "no-match-found": "Unable to match. The notes say why.",
  "no-art-any-more": `This work is no longer art. ${UNCHANGED}`,
  "work-gone": "This work is no longer in your art folder.",
  "works-without-model": `The Curator has no model. ${UNCHANGED}`,
  "model-lost": `The model does not answer. ${UNCHANGED}`,
  "waits-for-wikiart": "This work waits until WikiArt can be asked again.",
  "tries-again": ({ why }) => `${why} ${UNCHANGED} It tries again.`,
  "stopped-by-requests": ({ requests }) =>
    `Stopped after ${counted(requests, REQUESTS)} to the model.`,
  "stopped-by-time": ({ seconds }) => `Stopped after ${timeLimit(seconds)}.`,
  "tools-misused":
    "Stopped: the model kept asking for what its tools cannot do.",
  "answers-unusable": "Stopped: the model’s answers could not be used.",
  "art-kept-changing":
    "Stopped: your art or its folders changed again and again meanwhile.",
  "nothing-saved": "The Curator ended without saving details.",
  "went-wrong": "Something went wrong.",
  "lists-stopped": `Stopped. ${STAY}`,
  "lists-without-model": `The Curator has no model. ${STAY}`,
  "lists-went-wrong": `Something went wrong. ${STAY}`,
  "lists-none": `It ended without a suggestion. ${STAY}`,
  "lists-stopped-by-requests": ({ requests }) =>
    `Stopped after ${counted(requests, REQUESTS)} to the model without a suggestion. ${STAY}`,
  "lists-stopped-by-time": ({ seconds }) =>
    `Stopped after ${timeLimit(seconds)} without a suggestion. ${STAY}`,
  "lists-tools-misused": `Stopped: the model kept asking for what its tools cannot do without a suggestion. ${STAY}`,
  "lists-answers-unusable": `Stopped: the model’s answers could not be used without a suggestion. ${STAY}`,
  "lists-art-kept-changing": `Stopped without a suggestion: your art or its folders changed again and again meanwhile. ${STAY}`,
  "lists-model-unreachable": `Stopped: the model could not be reached without a suggestion. ${STAY}`,
  "lists-ready": "The Curator has a suggestion.",
  "lists-nothing-new": "The Curator has no new suggestions.",
  "lists-additions": ({ entries }) =>
    `The Curator has ${counted(entries, { one: "suggestion", other: "suggestions" })}.`,
};
