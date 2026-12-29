import { useRef, type ReactNode } from "react";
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
import { countedOf, heading, headingText, wikiArtWait } from "./queueWords";
import NotTranslated from "./NotTranslated";
import {
  TranslatedCount,
  TranslatingTally,
  WhatFollows,
} from "./TranslatingProgress";

export interface QueueLink {
  href: string;
  onOpen: () => void;
}

export interface QueueLinks {
  /** The wall with the works of a status. */
  status: (status: CurationStatus) => QueueLink;
  /** The wall with the works that could not be translated into a language. */
  untranslated: (language: string) => QueueLink;
  /** The page of a work. */
  work: (id: string) => QueueLink;
}

function about(
  work: FinishedWork,
  { progress, translating }: QueueWords,
  shared: SharedMessages,
): ReactNode {
  if (work.is_translated !== undefined) {
    return work.is_translated
      ? translating.translated
      : translating.notTranslated;
  }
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
  onStart,
}: {
  status: QueueStatus;
  links: QueueLinks;
  /** Ask what to curate again in all art. */
  onCurateAgain: () => void;
  /** Start the first run, which the ledge has no room for while it translates. */
  onStart: () => void;
}) {
  const langOf = useLangOf();
  const headingRef = useRef<HTMLHeadingElement>(null);
  const words = useMessages(messages);
  const { progress } = words;
  const shared = useMessages(sharedMessages);
  const { labels, number } = shared;
  const waits = wikiArtWait(status, words);
  const counted = countedOf(status);
  const isTranslating = status.leads === "translating";
  // Translating can be under way before the first run is.
  const canStart = isTranslating && !status.started && status.more > 0;
  return (
    <section
      className="label-card queue-label queue-progress"
      aria-label={progress.name}
    >
      <h1 ref={headingRef} className="queue-title" tabIndex={-1}>
        {heading(status, words)}
      </h1>
      <p className="queue-soft" role="status">
        {headingText(status, words)}
      </p>
      {counted && (
        <>
          <p className="queue-count">
            {counted.areNames ? (
              <>
                {number(counted.done)}{" "}
                <span>{words.translating.ofNames(counted.of)}</span>
              </>
            ) : (
              progress.done(counted.done, counted.of, (small) => (
                <span>{small}</span>
              ))
            )}
          </p>
          <QueueBar counted={counted} />
        </>
      )}
      {isTranslating && status.translated && (
        <TranslatedCount translated={status.translated} />
      )}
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
      {isTranslating && <TranslatingTally status={status} links={links} />}
      {!isTranslating && (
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
      )}
      <WhatFollows status={status} />
      <NotTranslated
        status={status}
        links={links}
        onOrdered={() => headingRef.current?.focus({ preventScroll: true })}
      />
      {/* Before, starting goes through everything, and after, the ledge offers it. */}
      {isUnderWay(status.state) && (
        <button
          type="button"
          className="text-link queue-again"
          onClick={canStart ? onStart : onCurateAgain}
        >
          {canStart ? words.actions.start : progress.everythingAgain}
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
