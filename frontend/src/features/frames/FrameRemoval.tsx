import { useId, useRef, useState } from "react";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import { removeFrame, type Frame } from "@/lib/framesApi";
import { frameProblem } from "@/lib/frameWords";
import { sharedMessages } from "@/lib/language/messages";
import { pressAway } from "@/lib/pressAway";
import { asError } from "@/lib/requestErrors";
import { messages, type FrameWords } from "./messages";

/** Deleting works may first have to wake the TV, which takes a while. */
type Busy = "deleting" | "removing" | null;

/** What becomes of the works that Artwall sent. */
function worksWords(
  { works, deletable, state }: Frame,
  words: FrameWords["removal"],
): string[] {
  if (works === 0) {
    return [words.noWorks];
  }
  if (state !== "connected") {
    return [words.unreachable(works)];
  }
  return [words.works(works), ...(deletable < works ? [words.someStay] : [])];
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
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages).removal;
  const [asking, setAsking] = useState(false);
  const [problem, setProblem] = useState<Error | null>(null);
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
        {words.start(frame.name)}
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
        setBusy(null);
        setProblem(asError(reason));
        frames.reload();
      },
    );
  };
  const { deletable } = frame;
  const why = problem && frameProblem(problem, shared);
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
      <b id={`${questionId}-title`}>{words.title(frame.name)}</b>
      <span id={`${questionId}-words`}>
        {[
          ...worksWords(frame, words),
          ...(next ? [words.nextFavorite(next.name)] : []),
        ].join(" ")}
      </span>
      {why && <span role="alert">{words.failed(why.title, why.advice)}</span>}
      <span role="status">{busy === "deleting" && words.deleting}</span>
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
          {shared.forms.cancel}
        </button>
        {/* Not really disabled, because that would drop the keyboard focus. */}
        <button
          type="button"
          className="text-link"
          aria-disabled={busy !== null}
          onClick={() => remove(false)}
        >
          {canDelete ? words.keepWorks : words.remove}
        </button>
        {canDelete && (
          <button
            type="button"
            className="text-link"
            aria-disabled={busy !== null}
            onClick={() => remove(true)}
          >
            {words.withWorks(deletable)}
          </button>
        )}
      </div>
    </div>
  );
}
