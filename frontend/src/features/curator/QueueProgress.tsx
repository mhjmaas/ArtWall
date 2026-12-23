import { dayAndMonth } from "@/lib/dates";
import { followInPage } from "@/lib/navigation/routing";
import { statusName, type CurationStatus } from "@/lib/curation";
import {
  COUNTED,
  thumbnailOf,
  type FinishedWork,
  type QueueStatus,
} from "./queueApi";
import { count, heading, headingText, wikiArtWait } from "./queueWords";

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

function about(work: FinishedWork): string {
  if (work.status === "unable-to-match") {
    return work.notes ? `Unable to match: ${work.notes}` : "Unable to match";
  }
  return [work.artist, work.style].filter(Boolean).join(", ") || "Curated";
}

/** How far the Curator is: the count, the time left, each status, and the works
 * that it finished last. */
export default function QueueProgress({
  status,
  links,
}: {
  status: QueueStatus;
  links: QueueLinks;
}) {
  const share = status.of
    ? Math.round((status.done / status.of) * 1000) / 10
    : 0;
  const waits = wikiArtWait(status);
  return (
    <section
      className="label-card queue-label queue-progress"
      aria-label="How far the Curator is"
    >
      <h1 className="queue-title">{heading(status.state)}</h1>
      <p className="queue-soft" role="status">
        {headingText(status)}
      </p>
      <p className="queue-count">
        {count(status.done)} <span>of {count(status.of)} works</span>
      </p>
      <div
        className="queue-bar"
        role="img"
        aria-label={`${share} percent done`}
      >
        <i style={{ width: `${Math.max(share, 0.6)}%` }} />
      </div>
      {waits && (
        <p role="status" className="queue-waits">
          <b>{waits.who}</b> {waits.why}
        </p>
      )}
      {status.web_spent_until && (
        <p role="status" className="queue-waits">
          <b>The web searches for this month are used up.</b> The Curator goes on
          without them until {dayAndMonth(status.web_spent_until)}. You can allow
          more under Metadata sources.
        </p>
      )}
      <div className="queue-tally">
        {COUNTED.map((id) => {
          const link = links.status(id);
          return (
            <a key={id} href={link.href} onClick={followInPage(link.onOpen)}>
              {statusName(id)}
              <b>{count(status.counts[id])}</b>
            </a>
          );
        })}
      </div>
      {status.finished.length > 0 && (
        <>
          <h2 className="queue-subhead" id="just-done">
            Just done
          </h2>
          <ul className="queue-done" aria-labelledby="just-done">
            {status.finished.map((work) => {
              const link = links.work(work.id);
              return (
                <li key={work.id}>
                  <a href={link.href} onClick={followInPage(link.onOpen)}>
                    <img src={thumbnailOf(work.id)} alt="" />
                    <span>
                      <b>{work.title}</b>
                      <span>{about(work)}</span>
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
