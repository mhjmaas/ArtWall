import { useRef } from "react";
import { useCardGlide } from "@/hooks/useCardGlide";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import NotesInOneText, { hasNotes } from "@/components/NotesInOneText";
import ConnectionBox from "@/components/ConnectionBox";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import CuratorSteps from "./CuratorSteps";
import { messages, type QueueWords } from "./language/queue/messages";
import Fading from "./motion/Fading";
import { useItemsGlide } from "./motion/useItemsGlide";
import { useSteadyStatus } from "./motion/useSteadyStatus";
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
  const about = `${work.id} ${busy ? "now" : "still"}`;
  return (
    <section
      data-item="now"
      className={`label-card gliding-card trying-now ${stopped ? "" : "trying-now-steady"}`}
      aria-label={now.name}
    >
      <WorkPicture work={work} />
      <Fading about={about} className="trying-now-words">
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
  const words = useMessages(messages);
  const tried = new Set(works.map(({ id }) => id));
  const busy = status.busy.filter(({ id }) => tried.has(id));
  const busyIds = new Set(busy.map(({ id }) => id));
  const waiting = works.filter(isWaiting);
  const done = works.length - waiting.length;
  const now = busy[0] ?? waiting[0];
  const stopped = STOPPED[status.state];
  const { action, label } = stopped ?? {};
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
        ref={cardRef}
        className="label-card gliding-card queue-label"
        aria-label={words.progress.name}
      >
        <div ref={wordsRef}>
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
          {finished.length > 0 && (
            <>
              <h3 className="queue-subhead">{words.progress.justDone}</h3>
              <div ref={doneRef} className="trying-done">
                {finished.map((work, index) => (
                  <div key={work.id} data-item={work.id}>
                    <DoneWork work={work} />
                    {index === 0 && hasNotes(notesOf(work)) && (
                      <p className="trying-notes">
                        <NotesInOneText notes={notesOf(work)} />
                      </p>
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
