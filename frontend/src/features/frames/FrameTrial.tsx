import { useState } from "react";
import type { Frames } from "@/hooks/useFrames";
import {
  frameProblem,
  showAWork,
  takeWorkOff,
  type Frame,
  type FrameProblem,
} from "@/lib/framesApi";

type Busy = "showing" | "taking-off" | null;

function trialWords(frame: Frame, busy: Busy): { title: string; more: string } {
  if (busy === "showing") {
    return {
      title: "Sending one of your works…",
      more: "This takes a few seconds.",
    };
  }
  if (frame.trying && frame.shows) {
    return {
      title: `${frame.shows.title} is on it now`,
      more: "Take it off, and the TV shows what was there before.",
    };
  }
  return {
    title: "See it work",
    more: "Shows one of your works. The TV goes to art mode for it.",
  };
}

/** Checks a Frame with one of the user's works, which can be taken off again. */
export default function FrameTrial({
  frame,
  frames,
}: {
  frame: Frame;
  frames: Frames;
}) {
  const [busy, setBusy] = useState<Busy>(null);
  const [problem, setProblem] = useState<FrameProblem | null>(null);
  const { title, more } = trialWords(frame, busy);

  const press = () => {
    if (busy) {
      return;
    }
    setBusy(frame.trying ? "taking-off" : "showing");
    setProblem(null);
    (frame.trying ? takeWorkOff : showAWork)(frame.id)
      .then(frames.keep, (reason: unknown) => {
        setProblem(frameProblem(reason));
        frames.reload();
      })
      .finally(() => setBusy(null));
  };
  return (
    <>
      <div className="switch-row frame-row">
        <span role="status">
          <span>{title}</span>
          <small>{more}</small>
        </span>
        {/* Not really disabled, because that would drop the keyboard focus. */}
        <button
          type="button"
          className="button"
          aria-disabled={busy !== null}
          onClick={press}
        >
          {frame.trying ? "Take it off" : "Show a work"}
        </button>
      </div>
      {problem && (
        <p role="alert" className="edit-problem">
          {problem.title}. {problem.advice}
        </p>
      )}
    </>
  );
}
