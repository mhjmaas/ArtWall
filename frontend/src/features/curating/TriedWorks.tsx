import type { ReactNode } from "react";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { useMessages } from "@/hooks/useMessages";
import type { Labels } from "@/lib/labels";
import { sharedMessages } from "@/lib/language/messages";
import { withPrefix } from "@/lib/navigation/prefix";
import { sizedAddress } from "@/lib/thumbnailSize";
import { curatedRows } from "./origins";

interface TriedWorksProps {
  /** The works that the Curator tried, in their order. */
  works: CompleteArtwork[];
  /** Why some are missing. */
  problem: string | null;
  /** The ways on. */
  children: ReactNode;
}

/** What came of the works, in a sentence. */
function summary(works: CompleteArtwork[]): string {
  const count = (status: CompleteArtwork["curation_status"]) =>
    works.filter(({ curation_status }) => curation_status === status).length;
  const unmatched = count("unable-to-match");
  const curated = `${count("curated")} curated`;
  return `${unmatched ? `${curated}, ${unmatched} without a match` : curated}. The Curator waits for you.`;
}

/** What it says of a work besides what changed, by its status. */
function statusWords(
  work: CompleteArtwork,
  { statuses }: Labels,
): string | null {
  if (work.match_not_confirmed) {
    return statuses["match-not-confirmed"];
  }
  return ["not-curated", "unable-to-match"].includes(work.curation_status)
    ? statuses[work.curation_status]
    : null;
}

/** The works that the Curator tried first, once it is done with them: each picture,
 * what changed and where it came from, and its notes. */
export default function TriedWorks({
  works,
  problem,
  children,
}: TriedWorksProps) {
  const { labels } = useMessages(sharedMessages);
  return (
    <section
      className="first-setup-panel"
      aria-labelledby="tried-heading"
    >
      <h2 id="tried-heading">
        {works.length === 1 ? "The first work" : `The first ${works.length} works`}
      </h2>
      <p className="first-setup-hint" role="status">
        {summary(works)}
      </p>
      {problem && <p role="alert">{problem}</p>}
      <ul className="tried-works" aria-label="The works tried">
        {works.map((work) => (
          <li key={work.id}>
            <img
              src={withPrefix(sizedAddress(work.thumbnail_url, "small"))}
              alt={work.title}
            />
            <div>
              <b>{work.title}</b>
              {work.artist && <span>{work.artist}</span>}
              {statusWords(work, labels) && (
                <span className="tried-status">
                  {statusWords(work, labels)}
                </span>
              )}
              {curatedRows(work).map(({ who, what }) => (
                <span key={`${who} ${what}`}>
                  {who}: {what}
                </span>
              ))}
              {work.curators_notes && (
                <span className="tried-notes">{work.curators_notes}</span>
              )}
            </div>
          </li>
        ))}
      </ul>
      <div className="first-setup-actions">{children}</div>
    </section>
  );
}
