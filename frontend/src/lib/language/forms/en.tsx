import type { ReactNode } from "react";
import { english } from "@/lib/language/writing";

const { counted, languageName } = english;

const changes = { one: "change", other: "changes" };

/** What the parts of every form say. */
export const en = {
  /** Before where a value came from, for screen readers. */
  from: "From:",
  opensInNewTab: (name: string) => `${name}, opens in a new tab`,
  /** Below a text that was emptied, which there is one of for each language. */
  emptied: (language: string, others: string[]) => {
    const stays =
      others.length === 1
        ? `The text in ${languageName(others[0])} stays.`
        : "The texts in other languages stay.";
    return `Empty in ${languageName(language)} only. ${stays}`;
  },
  /** The changes in the form. Phones have no room to show the rest. */
  unsaved: (count: number, rest: (words: string) => ReactNode) => (
    <>
      {counted(count, changes)}
      {rest(", not saved yet")}
    </>
  ),
  noChanges: "No changes",
  cancel: "Cancel",
  saving: "Saving…",
  leaving: {
    title: "Leave without saving?",
    text: (count: number) =>
      counted(count, { one: "unsaved change", other: "unsaved changes" }),
    stay: "Keep editing",
    leave: "Discard",
  },
};
