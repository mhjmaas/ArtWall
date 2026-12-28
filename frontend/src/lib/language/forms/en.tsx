import type { ReactNode } from "react";
import { english } from "@/lib/language/writing";

const { counted } = english;

const changes = { one: "change", other: "changes" };

/** What the parts of every form say. */
export const en = {
  /** Before where a value came from, for screen readers. */
  from: "From:",
  opensInNewTab: (name: string) => `${name}, opens in a new tab`,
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
