import { useId, useRef, useState } from "react";
import type { Frames } from "@/hooks/useFrames";
import { frameProblem, removeFrame, type Frame } from "@/lib/framesApi";
import { pressAway } from "@/lib/pressAway";

/** Deleting works may first have to wake the TV, which takes a while. */
type Busy = "deleting" | "removing" | null;

const worksOf = (count: number) => (count === 1 ? "1 work" : `${count} works`);

/** What becomes of the works that Artwall sent. */
function worksWords({ works, deletable, state }: Frame): string {
  if (works === 0) {
    return "Nothing that Artwall sent is on it.";
  }
  const one = works === 1;
  if (state !== "connected") {
    return `The TV cannot be reached, so ${worksOf(works)} that Artwall sent ${one ? "stays" : "stay"} on it.`;
  }
  const sent = `${worksOf(works)} that Artwall sent ${one ? "is" : "are"} still on it.`;
  return deletable < works
    ? `${sent} What is on its screen, and favorites on the TV, stay in any case.`
    : sent;
}

/** Removes a Frame, after asking what to do with the works on it. */
export default function FrameRemoval({
  frame,
  frames,
  onRemoved,
}: {
  frame: Frame;
  frames: Frames;
  onRemoved: () => void;
}) {
  const [asking, setAsking] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const questionRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const questionId = useId();

  if (!asking) {
    return (
      <button
        ref={buttonRef}
        type="button"
        className="text-link frame-remove"
        onClick={(event) =>
          pressAway(
            event,
            () => setAsking(true),
            () => questionRef.current,
          )
        }
      >
        Remove the {frame.name}
      </button>
    );
  }

  const next = frame.favorite
    ? frames.frames.find(({ id }) => id === frames.household?.next_favorite)
    : undefined;
  const remove = (withWorks: boolean) => {
    if (busy) {
      return;
    }
    setProblem(null);
    setBusy(withWorks ? "deleting" : "removing");
    removeFrame(frame.id, withWorks).then(
      (told) => {
        frames.keep(told);
        onRemoved();
      },
      (reason: unknown) => {
        const { title, advice } = frameProblem(reason);
        setBusy(null);
        setProblem(`It was not removed. ${title}. ${advice}`);
        frames.reload();
      },
    );
  };
  const { deletable } = frame;
  const canDelete = frame.state === "connected" && deletable > 0;
  return (
    <div
      ref={questionRef}
      className="frame-question"
      role="alertdialog"
      aria-labelledby={`${questionId}-title`}
      aria-describedby={`${questionId}-words`}
      tabIndex={-1}
    >
      <b id={`${questionId}-title`}>Remove the {frame.name}?</b>
      <span id={`${questionId}-words`}>
        {worksWords(frame)}
        {next && ` The ${next.name} becomes your favorite.`}
      </span>
      {problem && <span role="alert">{problem}</span>}
      <span role="status">{busy === "deleting" && "Deleting the works…"}</span>
      <div>
        <button
          type="button"
          className="text-link"
          onClick={(event) =>
            pressAway(
              event,
              () => setAsking(false),
              () => buttonRef.current,
            )
          }
        >
          Cancel
        </button>
        {/* Not really disabled, because that would drop the keyboard focus. */}
        <button
          type="button"
          className="text-link"
          aria-disabled={busy !== null}
          onClick={() => remove(false)}
        >
          {canDelete ? "Remove it, keep the works" : "Remove it"}
        </button>
        {canDelete && (
          <button
            type="button"
            className="text-link"
            aria-disabled={busy !== null}
            onClick={() => remove(true)}
          >
            Remove it and {deletable === 1 ? "1 work" : `the ${deletable} works`}
          </button>
        )}
      </div>
    </div>
  );
}
