import { useState, type Ref } from "react";
import FrameScreen from "@/components/FrameScreen";
import { StarIcon } from "@/components/icons";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import { frameNote, frameProblem } from "@/lib/frameWords";
import { makeFavorite } from "@/lib/framesApi";
import { sharedMessages } from "@/lib/language/messages";
import { asError } from "@/lib/requestErrors";
import { messages } from "./messages";

interface FrameChoiceProps {
  frames: Frames;
  onClose: () => void;
  /** Another Frame is the favorite now. */
  onChosen: () => void;
  ref: Ref<HTMLElement>;
}

/** All Frames, to choose where sending goes. Choosing one does not send yet. */
export default function FrameChoice({
  frames,
  onClose,
  onChosen,
  ref,
}: FrameChoiceProps) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages).choice;
  const [problem, setProblem] = useState<Error | null>(null);

  const choose = (id: string) => {
    if (id === frames.favorite?.id) {
      onClose();
      return;
    }
    makeFavorite(id).then(
      (told) => {
        frames.keep(told);
        onChosen();
        onClose();
      },
      (reason: unknown) => setProblem(asError(reason)),
    );
  };

  return (
    <section
      ref={ref}
      className="frame-choice label-card"
      role="dialog"
      aria-label={words.label}
      tabIndex={-1}
      data-own-keys
    >
      <h2>{words.title}</h2>
      <ul>
        {frames.frames.map((frame) => (
          <li key={frame.id}>
            <button
              type="button"
              className="frame-choice-row"
              aria-pressed={frame.favorite}
              onClick={() => choose(frame.id)}
            >
              <FrameScreen artwork={frame.shows} />
              <span>
                <b>{frame.name}</b> <small>{frameNote(frame, shared)}</small>
              </span>
              {frame.favorite && <StarIcon label={shared.frame.favorite} />}
            </button>
          </li>
        ))}
      </ul>
      {problem && (
        <p role="alert" className="frame-choice-problem">
          {words.notChosen(frameProblem(problem, shared).advice)}
        </p>
      )}
      <p className="frame-choice-hint">{words.hint}</p>
    </section>
  );
}
