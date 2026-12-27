import { useEffect, useRef, useState } from "react";
import type { Frames } from "@/hooks/useFrames";
import { fieldProblems } from "@/lib/requestErrors";
import {
  checkFrame,
  connectFrame,
  connectFrameAgain,
  frameProblem,
  lookForTv,
  moveFrame,
  stopConnecting,
  type FoundTv,
  type Frame,
  type FrameProblem,
} from "@/lib/framesApi";

/** An address that is complete, so that Artwall can look there without waiting for
 * the field to be left. */
const COMPLETE = /^\s*\d{1,3}(\.\d{1,3}){3}(:\d{1,5})?\s*$/;
/** Long enough to type another digit, in milliseconds. */
const PAUSE = 600;

/** How far connecting a TV is. */
export type LinkStep =
  /** Nothing goes on: the Frame is as it is known, or no address is entered. */
  | { at: "rest" }
  /** Another address is being typed. */
  | { at: "typing" }
  | { at: "looking"; address: string }
  /** The Frame that is connected is asked again. */
  | { at: "checking" }
  | { at: "found"; address: string; tv: FoundTv }
  /** The TV asks the user. */
  | { at: "asking"; address: string }
  /** The Frame is at the address that was entered for it. */
  | { at: "moved" }
  | { at: "problem"; address: string; problem: FrameProblem };

export interface FrameLink {
  /** What is in the field. */
  address: string;
  step: LinkStep;
  enter: (address: string) => void;
  /** The field was left, so what is in it is all of the address. */
  leave: () => void;
  /** Look at the address again, or ask the Frame again. */
  tryAgain: () => void;
  /** Have the TV ask whether Artwall may connect. */
  connect: () => void;
  stop: () => void;
}

interface FrameLinkOptions {
  /** The connected Frame whose address it is. Null for a new one. */
  frame: Frame | null;
  frames: Frames;
  /** Another Frame is connected now. */
  onConnected: (id: string) => void;
  /** The TV at this address asks the user, or null once it does not any more. */
  onAsking?: (address: string | null) => void;
}

/** Connect a TV step by step: look for it at the address, and then have it ask the
 * user. For a Frame that is connected, follow it to another address. */
export function useFrameLink({
  frame,
  frames,
  onConnected,
  onAsking,
}: FrameLinkOptions): FrameLink {
  const [address, setAddress] = useState(frame?.address ?? "");
  const [step, setStep] = useState<LinkStep>({ at: "rest" });
  const timerRef = useRef<number | undefined>(undefined);
  const lookupRef = useRef<AbortController | null>(null);
  const giveUp = () => {
    window.clearTimeout(timerRef.current);
    lookupRef.current?.abort();
  };
  useEffect(() => giveUp, []);

  const look = (entered: string) => {
    giveUp();
    const { signal } = (lookupRef.current = new AbortController());
    setStep({ at: "looking", address: entered });
    const show = (next: LinkStep) => !signal.aborted && setStep(next);
    const found = async (): Promise<LinkStep> => {
      if (!frame) {
        const tv = await lookForTv(entered, signal);
        return { at: "found", address: entered, tv };
      }
      const told = await moveFrame(frame.id, entered, signal);
      frames.keep(told);
      return told.found.outcome === "same"
        ? { at: "moved" }
        : { at: "found", address: entered, tv: told.found };
    };
    found().then(show, (reason: unknown) => {
      const { address: wrong } = fieldProblems(reason);
      const problem = wrong
        ? { kind: "no-address", title: "This is not an address", advice: wrong }
        : frameProblem(reason);
      show({ at: "problem", address: entered, problem });
    });
  };

  const enter = (typed: string) => {
    giveUp();
    setAddress(typed);
    const entered = typed.trim();
    if (entered === (frame?.address ?? "")) {
      setStep({ at: "rest" });
      return;
    }
    setStep({ at: "typing" });
    if (COMPLETE.test(typed)) {
      timerRef.current = window.setTimeout(() => look(entered), PAUSE);
    }
  };

  /** Wait for the user's answer on the TV. */
  const ask = (asked: string, request: () => Promise<void>, before: LinkStep) => {
    setStep({ at: "asking", address: asked });
    onAsking?.(asked);
    request().then(
      () => {
        // Another TV is a Frame of its own now, so this one is as it was.
        setAddress(frame?.address ?? asked);
        setStep({ at: "rest" });
        onAsking?.(null);
      },
      (reason: unknown) => {
        const problem = frameProblem(reason);
        setStep(
          problem.kind === "stopped"
            ? before
            : { at: "problem", address: asked, problem },
        );
        onAsking?.(null);
      },
    );
  };

  return {
    address,
    step,
    enter,
    leave: () => {
      if (step.at === "typing" && address.trim()) {
        look(address.trim());
      }
    },
    tryAgain: () => {
      if ("address" in step) {
        look(step.address);
      } else if (frame) {
        setStep({ at: "checking" });
        checkFrame(frame.id, true).then(
          (told) => {
            frames.keep(told);
            setStep({ at: "rest" });
          },
          (reason: unknown) =>
            setStep({
              at: "problem",
              address: frame.address,
              problem: frameProblem(reason),
            }),
        );
      }
    },
    connect: () => {
      if ("address" in step) {
        const { address: asked } = step;
        const connectHere = async () => {
          const told = await connectFrame(asked);
          frames.keep(told);
          onConnected(told.connected);
        };
        ask(asked, connectHere, step.at === "found" ? step : { at: "typing" });
      } else if (frame) {
        const connectAgain = async () => {
          frames.keep(await connectFrameAgain(frame.id));
        };
        ask(frame.address, connectAgain, { at: "rest" });
      }
    },
    stop: () => {
      if (step.at === "asking") {
        stopConnecting(step.address).then(frames.keep, () => undefined);
      }
    },
  };
}
