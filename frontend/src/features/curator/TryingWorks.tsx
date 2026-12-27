import { useRef } from "react";
import ConnectionBox from "@/components/ConnectionBox";
import { useCardGlide } from "@/hooks/useCardGlide";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import CuratorSteps from "./CuratorSteps";
import Fading from "./motion/Fading";
import { useItemsGlide } from "./motion/useItemsGlide";
import { useSteadyStatus } from "./motion/useSteadyStatus";
import {
  thumbnailOf,
  type BusyWork,
  type FinishedWork,
  type QueueAction,
  type QueueState,
  type QueueStatus,
} from "./queueApi";
import { heading, headingText, lookingAt, timeLeft } from "./queueWords";
import WorkPicture from "./WorkPicture";

interface TryingWorksProps {
  /** The works that the Curator tries, in their order. */
  works: CompleteArtwork[];
  status: QueueStatus;
  onAsk: (action: QueueAction) => void;
}

/** Why it stands still, and what the user can do about it. */
const STOPPED: Partial<
  Record<QueueState, { more?: string; label?: string; action?: QueueAction }>
> = {
  lost: {
    more: "Check whether the computer with the model is on.",
    label: "Try again now",
    action: "try-again",
  },
  pausing: { label: "Continue", action: "continue" },
  paused: { label: "Continue", action: "continue" },
  "no-model": { more: "Change the setup to connect one." },
};

const JUST_DONE = 3;

const isWaiting = (work: CompleteArtwork) => work.curation_status === "waiting";

function DoneWork({ work }: { work: FinishedWork }) {
  return (
    <div className="trying-done-work">
      <img src={thumbnailOf(work.id)} alt="" />
      <p>
        <b>{work.title}</b>
        {work.artist && <span>{work.artist}</span>}
        <span>
          {work.status === "unable-to-match"
            ? "Unable to match"
            : work.style
              ? `Curated. Style: ${work.style}`
              : "Curated"}
        </span>
      </p>
    </div>
  );
}

/** The work that it is at: its picture, the steps so far, and what it does now. */
function Now({
  work,
  busy,
  more,
  stopped,
}: {
  work: { id: string; title: string; artist: string | null };
  busy: BusyWork | null;
  /** How many others it does at the same time. */
  more: number;
  stopped: boolean;
}) {
  const about = `${work.id} ${busy ? "now" : "still"}`;
  return (
    <section
      data-item="now"
      className={`label-card gliding-card trying-now ${stopped ? "" : "trying-now-steady"}`}
      aria-label="What the Curator looks at"
    >
      <WorkPicture work={work} />
      <Fading about={about} className="trying-now-words">
        <p className="queue-soft queue-head trying-head">
          <span>{busy ? lookingAt(busy) : stopped ? "Stopped at" : "Next"}</span>
          {more > 0 && <span>and {more} more at the same time</span>}
        </p>
        <h2 className="queue-title">{work.title}</h2>
        {work.artist && <p className="queue-artist">{work.artist}</p>}
      </Fading>
      <Fading about={about} className="trying-now-steps">
        {busy && <CuratorSteps work={busy} />}
      </Fading>
    </section>
  );
}

/** The Curator at work on the first few works, for a user who meets it now: what it
 * does, how far it is, and why it decided what it did. */
export default function TryingWorks({
  works,
  status: told,
  onAsk,
}: TryingWorksProps) {
  const status = useSteadyStatus(told);
  const tried = new Set(works.map(({ id }) => id));
  const busy = status.busy.filter(({ id }) => tried.has(id));
  const busyIds = new Set(busy.map(({ id }) => id));
  const waiting = works.filter(isWaiting);
  const done = works.length - waiting.length;
  const now = busy[0] ?? waiting[0];
  const stopped = STOPPED[status.state];
  const { action } = stopped ?? {};
  const finished = status.finished
    .filter(({ id }) => tried.has(id))
    .slice(0, JUST_DONE);
  const pageRef = useRef<HTMLDivElement>(null);
  const cardRef = useRef<HTMLElement>(null);
  const wordsRef = useRef<HTMLDivElement>(null);
  const doneRef = useRef<HTMLDivElement>(null);
  // Whatever can give the card another height, or another place.
  const shown = JSON.stringify([status.state, finished.map(({ id }) => id)]);
  useItemsGlide(pageRef, { duration: "--duration-part" });
  useCardGlide(cardRef, wordsRef, shown, true);
  useItemsGlide(doneRef, { duration: "--duration-lift", clipped: true });
  return (
    <div ref={pageRef} className="trying">
      {stopped && (
        <div className="label-card trying-stopped" data-item="stopped">
          <ConnectionBox
            state="trouble"
            title={heading(status.state)}
            more={[headingText(status), stopped.more].filter(Boolean).join(" ")}
            tryAgain={stopped.label}
            onTryAgain={action && (() => onAsk(action))}
          />
        </div>
      )}
      {now && (
        <Now
          work={now}
          busy={busy[0] ?? null}
          more={Math.max(0, busy.length - 1)}
          stopped={stopped !== undefined}
        />
      )}
      <section
        ref={cardRef}
        className="label-card gliding-card queue-label"
        aria-label="How far the Curator is"
      >
        <div ref={wordsRef}>
          <div className="trying-far">
            <p className="queue-count" role="status">
              {done}{" "}
              <span>
                of {works.length} {works.length === 1 ? "work" : "works"} done
              </span>
            </p>
            {!stopped && <p className="queue-soft">{timeLeft(status)}</p>}
          </div>
          <ul className="trying-strip" aria-label="The works it tries">
            {works.map((work) => {
              const state = busyIds.has(work.id)
                ? "now"
                : isWaiting(work)
                  ? "waiting"
                  : "done";
              return (
                <li key={work.id} data-state={state}>
                  <img
                    src={thumbnailOf(work.id)}
                    alt={`${work.title}, ${state}`}
                  />
                </li>
              );
            })}
          </ul>
          {finished.length > 0 && (
            <>
              <h3 className="queue-subhead">Just done</h3>
              <div ref={doneRef} className="trying-done">
                {finished.map((work, index) => (
                  <div key={work.id} data-item={work.id}>
                    <DoneWork work={work} />
                    {index === 0 && work.notes && (
                      <p className="trying-notes">{work.notes}</p>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
