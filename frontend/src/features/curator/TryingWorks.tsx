import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import NotesInOneText, { hasNotes } from "@/components/NotesInOneText";
import ConnectionBox from "@/components/ConnectionBox";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import CuratorSteps from "./CuratorSteps";
import { messages, type QueueWords } from "./language/queue/messages";
import {
  notesOf,
  thumbnailOf,
  type BusyWork,
  type FinishedWork,
  type QueueAction,
  type QueueState,
  type QueueStatus,
} from "./queueApi";
import { headingText, timeLeft } from "./queueWords";
import WorkPicture from "./WorkPicture";

interface TryingWorksProps {
  /** The works that the Curator tries, in their order. */
  works: CompleteArtwork[];
  status: QueueStatus;
  onAsk: (action: QueueAction) => void;
}

/** Why it stands still, and what the user can do about it. */
const STOPPED: Partial<
  Record<
    QueueState,
    { label?: keyof QueueWords["actions"]; action?: QueueAction }
  >
> = {
  lost: { label: "tryAgainNow", action: "try-again" },
  pausing: { label: "continue", action: "continue" },
  paused: { label: "continue", action: "continue" },
  "no-model": {},
};

/** The same in words. */
function whyStopped(status: QueueStatus, words: QueueWords): string {
  switch (status.state) {
    case "lost":
      return words.trying.lost;
    case "no-model":
      return words.trying.noModel;
    default:
      return headingText(status, words);
  }
}

const JUST_DONE = 3;

const isWaiting = (work: CompleteArtwork) => work.curation_status === "waiting";

function DoneWork({ work }: { work: FinishedWork }) {
  const { progress, trying } = useMessages(messages);
  const langOf = useLangOf();
  return (
    <div className="trying-done-work">
      <img src={thumbnailOf(work.id)} alt="" />
      <p>
        <b lang={langOf(work.title_language)}>{work.title}</b>
        {work.artist && <span>{work.artist}</span>}
        <span>
          {work.status === "unable-to-match"
            ? progress.unmatched(null, () => null)
            : trying.curated(work.style)}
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
  work: Pick<BusyWork, "id" | "title" | "title_language" | "artist">;
  busy: BusyWork | null;
  /** How many others it does at the same time. */
  more: number;
  stopped: boolean;
}) {
  const { now } = useMessages(messages);
  const langOf = useLangOf();
  return (
    <section
      className={`label-card trying-now ${stopped ? "" : "trying-now-steady"}`}
      aria-label={now.name}
    >
      <WorkPicture work={work} />
      <div className="trying-now-words">
        <p className="queue-soft queue-head trying-head">
          <span>
            {busy
              ? now.lookingAt(busy.minutes)
              : stopped
                ? now.stoppedAt
                : now.next}
          </span>
          {more > 0 && <span>{now.others(more)}</span>}
        </p>
        <h2 className="queue-title" lang={langOf(work.title_language)}>
          {work.title}
        </h2>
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
  const words = useMessages(messages);
  const tried = new Set(works.map(({ id }) => id));
  const busy = status.busy.filter(({ id }) => tried.has(id));
  const busyIds = new Set(busy.map(({ id }) => id));
  const waiting = works.filter(isWaiting);
  const done = works.length - waiting.length;
  const now = busy[0] ?? waiting[0];
  const stopped = STOPPED[status.state];
  const { action, label } = stopped ?? {};
  const [latest, ...before] = status.finished
    .filter(({ id }) => tried.has(id))
    .slice(0, JUST_DONE);
  const notes = latest && notesOf(latest);
  return (
    <div className="trying">
      {stopped && (
        <div className="label-card trying-stopped">
          <ConnectionBox
            state="trouble"
            title={words.headings[status.state]}
            more={whyStopped(status, words)}
            tryAgain={label && words.actions[label]}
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
        aria-label={words.progress.name}
      >
        <div className="trying-far">
          <p className="queue-count" role="status">
            {words.trying.done(done, works.length, (small) => (
              <span>{small}</span>
            ))}
          </p>
          {!stopped && <p className="queue-soft">{timeLeft(status, words)}</p>}
        </div>
        <ul className="trying-strip" aria-label={words.trying.works}>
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
                  alt={words.trying.work[state](work.title)}
                />
              </li>
            );
          })}
        </ul>
        {latest && (
          <>
            <h3 className="queue-subhead">{words.progress.justDone}</h3>
            <div className="trying-done">
              <div>
                <DoneWork work={latest} />
                {notes && hasNotes(notes) && (
                  <p className="trying-notes">
                    <NotesInOneText notes={notes} />
                  </p>
                )}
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
