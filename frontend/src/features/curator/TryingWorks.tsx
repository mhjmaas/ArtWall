import ConnectionBox from "@/components/ConnectionBox";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import CuratorSteps from "./CuratorSteps";
import {
  thumbnailOf,
  type BusyWork,
  type FinishedWork,
  type QueueAction,
  type QueueState,
  type QueueStatus,
} from "./queueApi";
import { heading, headingText, lookingAt, timeLeft } from "./queueWords";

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
  return (
    <section
      className={`label-card trying-now ${stopped ? "" : "trying-now-steady"}`}
      aria-label="What the Curator looks at"
    >
      <div className="queue-picture">
        <img src={thumbnailOf(work.id)} alt={work.title} />
      </div>
      <div className="trying-now-words">
        <p className="queue-soft queue-head trying-head">
          <span>{busy ? lookingAt(busy) : stopped ? "Stopped at" : "Next"}</span>
          {more > 0 && <span>and {more} more at the same time</span>}
        </p>
        <h2 className="queue-title">{work.title}</h2>
        {work.artist && <p className="queue-artist">{work.artist}</p>}
      </div>
      <div className="trying-now-steps">
        {busy && <CuratorSteps work={busy} />}
      </div>
    </section>
  );
}

/** The Curator at work on the first few works, for a user who meets it now: what it
 * does, how far it is, and why it decided what it did. */
export default function TryingWorks({ works, status, onAsk }: TryingWorksProps) {
  const tried = new Set(works.map(({ id }) => id));
  const busy = status.busy.filter(({ id }) => tried.has(id));
  const busyIds = new Set(busy.map(({ id }) => id));
  const waiting = works.filter(isWaiting);
  const done = works.length - waiting.length;
  const now = busy[0] ?? waiting[0];
  const stopped = STOPPED[status.state];
  const { action } = stopped ?? {};
  const [latest, ...before] = status.finished
    .filter(({ id }) => tried.has(id))
    .slice(0, JUST_DONE);
  return (
    <div className="trying">
      {stopped && (
        <div className="label-card trying-stopped">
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
        className="label-card queue-label"
        aria-label="How far the Curator is"
      >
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
        {latest && (
          <>
            <h3 className="queue-subhead">Just done</h3>
            <div className="trying-done">
              <div>
                <DoneWork work={latest} />
                {latest.notes && <p className="trying-notes">{latest.notes}</p>}
              </div>
              {before.length > 0 && (
                <div>
                  {before.map((work) => (
                    <DoneWork key={work.id} work={work} />
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </section>
    </div>
  );
}
