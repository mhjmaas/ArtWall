import type { WordsOf } from "@/lib/language/codes/list";
import { english } from "@/lib/language/writing";

const { all, decimal, languageName, plural, timeLimit, titled } = english;

/** Asking the Curator for something, and the settings of its model and its log. */
export const curator: WordsOf<"curator"> = {
  "no-model": "Connect the Curator’s model first.",
  "only-art-curated": "Only art is curated.",
  "only-curated-translated":
    "Only art that the Curator or you looked at can be translated.",
  "curated-already": "The Curator is curating this work already.",
  "lists-suggested-already": "The Curator is suggesting lists already.",
  "model-address-not-accepted":
    "Enter an address that starts with http:// or https://.",
  "key-in-model-address":
    "Leave the key out of the address, and enter it below.",
  "model-name-too-long": "Enter a shorter name.",
  "model-key-not-accepted": "Enter the key as it was given to you.",
  "model-missed-nothing":
    "Only a model that missed something in its test can be used anyway.",
  "model-not-complete": "Enter an address and a model first.",
  "model-unreadable": ({ file }) =>
    `The Curator’s model in ${file} could not be read.`,
  "model-not-stored": "The Curator’s model could not be stored.",
  "logged-task-gone": "This task is not in the log.",
  "log-not-changed": "The Curator’s log could not be changed.",
};

const TOO_SHORT =
  "The program that runs the model may allow too short a conversation.";

/** What is wrong with the model, and what its test found. */
export const curatorModel: WordsOf<"curator-model"> = {
  "no-model-server": titled({
    title: "Something answers, but not as a model server",
    advice: "Check the address. It often ends in /v1.",
  }),
  "model-server-error": titled({
    title: "The model server answered with an error",
  }),
  "model-answer-too-long": titled({ title: "Its answer was far too long" }),
  "model-silent": ({ seconds }) =>
    titled({ title: `It did not answer within ${timeLimit(seconds)}` }),
  "nothing-at-model-address": titled({
    title: "Nothing answers at this address",
    advice: "Check it, and whether the computer with the model is on.",
  }),
  "model-answer-broke-off": titled({
    title: "Its answer broke off before it was complete",
  }),
  "model-key-refused": titled({
    title: "The address does not accept this key",
    advice: "Check it, or enter another one.",
  }),
  "model-key-needed": titled({
    title: "The address asks for a key",
    advice: "Enter it above.",
  }),
  "model-not-at-address": titled({
    title: "The address has no model with this name",
    advice: "Choose one of its models.",
  }),
  "model-answer-unreadable": titled({
    title: "Its answer could not be read",
    advice: "Check that the address is the one of a model server.",
  }),
  "model-answered": ({ seconds }) => `in ${decimal(seconds)} seconds`,
  "steps-make-faster": "which makes it faster",
  "tools-not-used": "It did not use the tools that Artwall gave it.",
  "long-message-forgotten": `The beginning of a long message got lost. ${TOO_SHORT}`,
  "long-message-refused": `A long message was too long for it. ${TOO_SHORT}`,
  "pictures-not-seen":
    "Without pictures, the Curator works with names and sources only.",
  "steps-not-together": "Without it, the Curator works more slowly.",
  "translation-not-saved": "It saved no translation.",
  "translation-in-another-language": ({ language }) =>
    `The translation has text in ${languageName(language)}.`,
  "translation-without-years": ({ years }) =>
    `The translation leaves out the ${plural(years.length, { one: "year", other: "years" })} ${all(years.map(String))}.`,
  "not-tried": "Not tried, because it does not answer.",
};
