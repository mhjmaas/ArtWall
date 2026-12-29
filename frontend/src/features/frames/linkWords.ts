/** How far connecting a TV is, in words, with what the user can do. */

import { frameProblem, frameProblemCode } from "@/lib/frameWords";
import type { Frame } from "@/lib/framesApi";
import type { SharedMessages } from "@/lib/language/messages";
import type { FrameWords } from "./messages";
import type { LinkStep } from "./useFrameLink";

/** What the button beside the words does. */
type LinkAction = "connect" | "stop" | "try-again";

export interface LinkWords {
  state: "none" | "busy" | "connected" | "trouble";
  title: string;
  more: string;
  action?: { label: string; does: LinkAction };
  /** The address is what is wrong. */
  wrong?: boolean;
  /** Tell where the TV shows its address. */
  help?: boolean;
}

type Code = ReturnType<typeof frameProblemCode>;

/** What asking on the TV once more helps with. */
const ASKS_AGAIN: Code[] = [
  "connecting-denied",
  "connecting-unanswered",
  "frame-refuses-art",
];
const NO_ADDRESS = "tv-address-not-accepted";
const TWICE = "tv-connected-already";
const WRONG: Code[] = [
  NO_ADDRESS,
  "nothing-at-address",
  "tv-is-no-frame",
  TWICE,
];

export function linkWords(
  step: LinkStep,
  frame: Frame | null,
  { link }: FrameWords,
  shared: SharedMessages,
): LinkWords {
  const tryAgain = { label: shared.tryAgain, does: "try-again" } as const;
  const askAgain = { label: link.askAgain, does: "connect" } as const;

  const problemWords = (error: Error): LinkWords => {
    const { title, advice } = frameProblem(error, shared);
    const code = frameProblemCode(error);
    const words: LinkWords = { state: "trouble", title, more: advice };
    if (ASKS_AGAIN.includes(code)) {
      return { ...words, action: askAgain };
    }
    const known = code === TWICE || code === NO_ADDRESS;
    return {
      ...words,
      wrong: WRONG.includes(code),
      help: code !== "frame-asleep" && code !== TWICE,
      action: known ? undefined : tryAgain,
    };
  };

  /** A connected Frame, as it answered when it was asked last. */
  const frameWords = (shown: Frame, moved: boolean): LinkWords => {
    switch (shown.state) {
      case "unknown":
        return { state: "busy", title: link.looking, more: link.at(shown.address) };
      case "connected":
        return {
          state: "connected",
          title: link.connected,
          more: moved
            ? link.moved
            : [shown.tv_name, shown.model].filter(Boolean).join(", "),
        };
      case "asleep":
        return { state: "trouble", ...link.asleep, action: tryAgain };
      case "silent":
        return { state: "trouble", ...link.silent, action: tryAgain, help: true };
      case "forgotten":
        return { state: "trouble", ...link.forgotten, action: askAgain };
    }
  };

  switch (step.at) {
    case "rest":
    case "moved":
      return frame
        ? frameWords(frame, step.at === "moved")
        : { state: "none", ...link.none, help: true };
    case "typing":
      return {
        state: "none",
        ...(frame ? link.another : link.none),
        help: true,
      };
    case "looking":
    case "checking":
      return {
        state: "busy",
        title: link.looking,
        more: link.at(
          step.at === "looking" ? step.address : (frame?.address ?? ""),
        ),
        help: true,
      };
    case "found":
      return {
        state: "connected",
        title: link.found(step.tv.name),
        more: frame ? link.foundOther(frame.name) : link.foundNew,
        action: { label: link.connect, does: "connect" },
      };
    case "asking":
      return {
        state: "busy",
        ...link.asking,
        action: { label: link.stop, does: "stop" },
      };
    case "problem":
      return problemWords(step.problem);
  }
}
