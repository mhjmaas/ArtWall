/** How far connecting a TV is, in words, with what the user can do. */

import type { Frame, FrameProblem } from "@/lib/framesApi";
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

const DENIED = ["denied", "unanswered", "no-art-mode"];
const WRONG = ["no-address", "nothing", "not-frame", "twice"];

const TRY_AGAIN = { label: "Try again", does: "try-again" } as const;
const ASK_AGAIN = { label: "Ask again", does: "connect" } as const;

function problemWords({ kind, title, advice }: FrameProblem): LinkWords {
  const words: LinkWords = { state: "trouble", title, more: advice };
  if (DENIED.includes(kind)) {
    return { ...words, action: ASK_AGAIN };
  }
  const known = kind === "twice" || kind === "no-address";
  return {
    ...words,
    wrong: WRONG.includes(kind),
    help: kind !== "asleep" && kind !== "twice",
    action: known ? undefined : TRY_AGAIN,
  };
}

/** A connected Frame, as it answered when it was asked last. */
function frameWords(frame: Frame, moved: boolean): LinkWords {
  switch (frame.state) {
    case "unknown":
      return {
        state: "busy",
        title: "Looking for your Frame…",
        more: `At ${frame.address}.`,
      };
    case "connected":
      return {
        state: "connected",
        title: "Connected",
        more: moved
          ? "This is the same TV, at its new address."
          : [frame.tv_name, frame.model].filter(Boolean).join(", "),
      };
    case "asleep":
      return {
        state: "trouble",
        title: "This Frame is asleep",
        more: "Turn it on with the remote, and try again.",
        action: TRY_AGAIN,
      };
    case "silent":
      return {
        state: "trouble",
        title: "This Frame does not answer",
        more: "It may be off. If it is on, it may have a new address: look it up on the TV, and enter it above.",
        action: TRY_AGAIN,
        help: true,
      };
    case "forgotten":
      return {
        state: "trouble",
        title: "This Frame does not accept Artwall any more",
        more: "Ask again, and choose Allow with the remote.",
        action: ASK_AGAIN,
      };
  }
}

export function linkWords(step: LinkStep, frame: Frame | null): LinkWords {
  switch (step.at) {
    case "rest":
    case "moved":
      if (frame) {
        return frameWords(frame, step.at === "moved");
      }
      return {
        state: "none",
        title: "Not connected yet",
        more: "Enter the address. Artwall then looks for your Frame there.",
        help: true,
      };
    case "typing":
      return {
        state: "none",
        title: frame ? "Another address" : "Not connected yet",
        more: "Enter the address. Artwall then looks for your Frame there.",
        help: true,
      };
    case "looking":
    case "checking":
      return {
        state: "busy",
        title: "Looking for your Frame…",
        more: `At ${step.at === "looking" ? step.address : frame?.address}.`,
        help: true,
      };
    case "found":
      return {
        state: "connected",
        title: `Found ${step.tv.name}`,
        more: frame
          ? `This is not your ${frame.name}. Connect it, and it becomes a Frame of its own.`
          : "Take the remote. The TV is going to ask whether Artwall may connect.",
        action: { label: "Connect", does: "connect" },
      };
    case "asking":
      return {
        state: "busy",
        title: "Look at your TV",
        more: "Choose Allow with the remote. The question goes away by itself after a while.",
        action: { label: "Stop", does: "stop" },
      };
    case "problem":
      return problemWords(step.problem);
  }
}
