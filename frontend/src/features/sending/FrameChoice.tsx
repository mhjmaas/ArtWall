import { useState, type Ref } from "react";
import FrameScreen from "@/components/FrameScreen";
import { StarIcon } from "@/components/icons";
import type { Frames } from "@/hooks/useFrames";
import { frameNote } from "@/lib/frameWords";
import { frameProblem, makeFavorite } from "@/lib/framesApi";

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
  const [problem, setProblem] = useState<string | null>(null);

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
      (reason: unknown) => setProblem(frameProblem(reason).advice),
    );
  };

  return (
    <section
      ref={ref}
      className="frame-choice label-card"
      role="dialog"
      aria-label="Choose a Frame"
      tabIndex={-1}
      data-own-keys
    >
      <h2>Send to</h2>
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
                <b>{frame.name}</b> <small>{frameNote(frame)}</small>
              </span>
              {frame.favorite && <StarIcon label="Favorite" />}
            </button>
          </li>
        ))}
      </ul>
      {problem && (
        <p role="alert" className="frame-choice-problem">
          The Frame could not be chosen. {problem}
        </p>
      )}
      <p className="frame-choice-hint">
        The one you choose becomes your favorite, so Artwall sends there next time
        too.
      </p>
    </section>
  );
}
