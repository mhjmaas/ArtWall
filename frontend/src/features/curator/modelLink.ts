/** Whether Artwall is connected to the address of the Curator's model, in words. */

import type { LookupProblem } from "./api";

export type ModelLink =
  | { state: "none" }
  | { state: "busy"; address: string }
  | { state: "connected"; names: string[] }
  | { state: "trouble"; problem: LookupProblem };

interface LinkWords {
  title: string;
  more: string;
}

/** The computer in an address, also in one that a browser does not take. */
const host = (address: string) =>
  address.replace(/^https?:\/\//i, "").split("/")[0];

export function linkWords(link: ModelLink): LinkWords {
  switch (link.state) {
    case "none":
      return {
        title: "Not connected yet",
        more: "Enter the address, and the key if it needs one. Artwall then looks up the models.",
      };
    case "busy":
      return {
        title: `Connecting to ${host(link.address)}…`,
        more: "Looking up which models it has.",
      };
    case "connected":
      return {
        title: "Connected",
        more: listsNone(link)
          ? "It does not say which models it has, so type the name."
          : `It has ${link.names.length} model${link.names.length === 1 ? "" : "s"}.`,
      };
    case "trouble":
      return { title: link.problem.message, more: link.problem.advice };
  }
}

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
): string | null {
  switch (link.state) {
    case "none":
      return address ? "There is no connection yet." : "Enter an address first.";
    case "busy":
      return "Waiting for the connection.";
    case "trouble":
      return "There is no connection yet.";
    case "connected":
      if (misses(link, model)) {
        return "Choose another model first.";
      }
      if (model) {
        return null;
      }
      return listsNone(link)
        ? "Type the name of the model first."
        : "Choose a model first.";
  }
}
