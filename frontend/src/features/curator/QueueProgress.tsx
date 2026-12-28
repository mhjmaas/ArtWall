import type { ReactNode } from "react";
import NotesInOneText, { textOfNotes } from "@/components/NotesInOneText";
import { followInPage } from "@/lib/navigation/routing";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import type { CurationStatus } from "@/lib/curation";
import QueueBar from "./QueueBar";
import {
  COUNTED,
  isUnderWay,
  notesOf,
  thumbnailOf,
  type FinishedWork,
  type QueueStatus,
} from "./queueApi";
import { messages, type QueueWords } from "./language/queue/messages";
import { headingText, wikiArtWait } from "./queueWords";

interface QueueLink {
  href: string;
  onOpen: () => void;
}

export interface QueueLinks {
  /** The wall with the works of a status. */
  status: (status: CurationStatus) => QueueLink;
  /** The page of a work. */
  work: (id: string) => QueueLink;
}

function about(
  work: FinishedWork,
  { progress }: QueueWords,
  shared: SharedMessages,
): ReactNode {
  if (work.status === "unable-to-match") {
    const notes = notesOf(work);
    return progress.unmatched(textOfNotes(notes, shared), () => (
      <NotesInOneText notes={notes} />
    ));
  }
  return (
    [work.artist, work.style].filter(Boolean).join(", ") || progress.curated
  );
}

/** How far the Curator is: the count, the time left, each status, and the works
 * that it finished last. */
export default function QueueProgress({
  status,
  links,
  onCurateAgain,
}: {
  status: QueueStatus;
  links: QueueLinks;
  /** Ask what to curate again in all art. */
  onCurateAgain: () => void;
}) {
  const langOf = useLangOf();
  const words = useMessages(messages);
  const { progress } = words;
  const shared = useMessages(sharedMessages);
  const { labels, number } = shared;
  const waits = wikiArtWait(status, words);
  return (
    <section
      className="label-card queue-label queue-progress"
      aria-label={progress.name}
    >
      <h1 className="queue-title">{words.headings[status.state]}</h1>
      <p className="queue-soft" role="status">
        {headingText(status, words)}
      </p>
      <p className="queue-count">
        {progress.done(status.done, status.of, (small) => (
          <span>{small}</span>
        ))}
      </p>
      <QueueBar status={status} />
      {waits && (
        <p role="status" className="queue-waits">
          <b>{waits.who}</b> {waits.why}
        </p>
      )}
      {status.web_spent_until && (
        <p role="status" className="queue-waits">
          <b>{progress.web.spent}</b>{" "}
          {progress.web.until(status.web_spent_until)}
        </p>
      )}
      <div className="queue-tally">
        {COUNTED.map((id) => {
          const link = links.status(id);
          return (
            <a key={id} href={link.href} onClick={followInPage(link.onOpen)}>
              {labels.statuses[id]}
              <b>{number(status.counts[id])}</b>
            </a>
          );
        })}
      </div>
      {/* Before, starting goes through everything, and after, the ledge offers it. */}
      {isUnderWay(status.state) && (
        <button
          type="button"
          className="text-link queue-again"
          onClick={onCurateAgain}
        >
          {progress.everythingAgain}
        </button>
      )}
      {status.finished.length > 0 && (
        <>
          <h2 className="queue-subhead" id="just-done">
            {progress.justDone}
          </h2>
          <ul className="queue-done" aria-labelledby="just-done">
            {status.finished.map((work) => {
              const link = links.work(work.id);
              return (
                <li key={work.id}>
                  <a href={link.href} onClick={followInPage(link.onOpen)}>
                    <img src={thumbnailOf(work.id)} alt="" />
                    <span>
                      <b lang={langOf(work.title_language)}>{work.title}</b>
                      <span>{about(work, words, shared)}</span>
                    </span>
                  </a>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
