/** Whether Artwall is connected to the address of the Curator's model. */

import { isToldCode, wordsWithTitle } from "@/lib/language/codes/list";
import type { SharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import { inPlainWords } from "@/lib/told";
import type { LookupProblem } from "./api";
import type { CuratorWords } from "./language/messages";

export type ModelLink =
  | { state: "none" }
  | { state: "busy"; address: string }
  | { state: "connected"; names: string[] }
  | { state: "trouble"; problem: LookupProblem }
  /** The request to look it up failed itself. */
  | { state: "trouble"; problem: null; reason: Error };

interface LinkWords {
  title: string;
  more: string;
}

/** The computer in an address, also in one that a browser does not take. */
const host = (address: string) =>
  address.replace(/^https?:\/\//i, "").split("/")[0];

export function linkWords(
  link: ModelLink,
  { link: words }: CuratorWords,
  shared: SharedMessages,
): LinkWords {
  switch (link.state) {
    case "none":
      return words.none;
    case "busy":
      return words.busy(host(link.address));
    case "connected":
      return {
        title: words.connected.title,
        more: listsNone(link)
          ? words.connected.noList
          : words.connected.models(link.names.length),
      };
    case "trouble":
      return link.problem
        ? troubleWords(link.problem, shared)
        : { title: words.notLookedUp, more: reasonOf(link.reason, shared) };
  }
}

function troubleWords({ told }: LookupProblem, shared: SharedMessages): LinkWords {
  const words = isToldCode(told) ? wordsWithTitle(told, shared.codes) : null;
  return words
    ? { title: words.title, more: words.advice }
    : { title: inPlainWords(told, shared), more: "" };
}

/** The setting that is wrong, when that is known. */
export const wrongPart = (link: ModelLink) =>
  link.state === "trouble" ? (link.problem?.part ?? null) : null;

/** Tell whether it is connected to an address that does not list its models. */
export function listsNone(link: ModelLink): boolean {
  return link.state === "connected" && link.names.length === 0;
}

/** Tell whether the address lists its models, without this one. */
export function misses(link: ModelLink, model: string): boolean {
  return (
    link.state === "connected" &&
    model !== "" &&
    link.names.length > 0 &&
    !link.names.includes(model)
  );
}

/** Why the model cannot be tested, or null when it can. */
export function whyNoTest(
  link: ModelLink,
  address: string,
  model: string,
  { whyNot }: CuratorWords["test"],
): string | null {
  switch (link.state) {
    case "none":
      return address ? whyNot.noConnection : whyNot.noAddress;
    case "busy":
      return whyNot.connecting;
    case "trouble":
      return whyNot.noConnection;
    case "connected":
      if (misses(link, model)) {
        return whyNot.otherModel;
      }
      if (model) {
        return null;
      }
      return listsNone(link) ? whyNot.noName : whyNot.noModel;
  }
}
