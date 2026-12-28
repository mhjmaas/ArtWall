import { useState } from "react";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import { showAWork, takeWorkOff, type Frame } from "@/lib/framesApi";
import { frameProblem } from "@/lib/frameWords";
import { sharedMessages } from "@/lib/language/messages";
import { asError } from "@/lib/requestErrors";
import { messages, type FrameWords } from "./messages";

type Busy = "showing" | "taking-off" | null;

function trialWords(
  { trying, shows }: Frame,
  busy: Busy,
  words: FrameWords["trial"],
): { title: string; more: string } {
  if (busy === "showing") {
    return words.showing;
  }
  return trying && shows ? words.shown(shows.title) : words.offer;
}

/** Checks a Frame with one of the user's works, which can be taken off again. */
export default function FrameTrial({
  frame,
  frames,
}: {
  frame: Frame;
  frames: Frames;
}) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages).trial;
  const [busy, setBusy] = useState<Busy>(null);
  const [problem, setProblem] = useState<Error | null>(null);
  const { title, more } = trialWords(frame, busy, words);
  const why = problem && frameProblem(problem, shared);

  const press = () => {
    if (busy) {
      return;
    }
    setBusy(frame.trying ? "taking-off" : "showing");
    setProblem(null);
    (frame.trying ? takeWorkOff : showAWork)(frame.id)
      .then(frames.keep, (reason: unknown) => {
        setProblem(asError(reason));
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
          {frame.trying ? words.takeOff : words.show}
        </button>
      </div>
      {why && (
        <p role="alert" className="edit-problem">
          {words.problem(why.title, why.advice)}
        </p>
      )}
    </>
  );
}
