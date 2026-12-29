import type { ReactNode } from "react";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import type { Labels } from "@/lib/labels";
import NotesInOneText, { hasNotes } from "@/components/NotesInOneText";
import { sharedMessages } from "@/lib/language/messages";
import { withPrefix } from "@/lib/navigation/prefix";
import { sizedAddress } from "@/lib/thumbnailSize";
import { messages } from "./messages";
import { curatedRows } from "./origins";

interface TriedWorksProps {
  /** The works that the Curator tried, in their order. */
  works: CompleteArtwork[];
  /** Why some are missing. */
  problem: string | null;
  /** The ways on. */
  children: ReactNode;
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

function TriedWork({ work }: { work: CompleteArtwork }) {
  const { origins } = useMessages(messages);
  const langOf = useLangOf();
  const shared = useMessages(sharedMessages);
  const status = statusWords(work, shared.labels);
  const notes = {
    curators: work.curators_notes,
    language: work.texts.notes.language,
    artwalls: work.artwalls_notes,
  };
  return (
    <li>
      <img
        src={withPrefix(sizedAddress(work.thumbnail_url, "small"))}
        alt={work.title}
        lang={langOf(work.title_language)}
      />
      <div>
        <b lang={langOf(work.title_language)}>{work.title}</b>
        {work.artist && <span>{work.artist}</span>}
        {status && <span className="tried-status">{status}</span>}
        {curatedRows(work, origins).map(({ who, what }) => (
          <span key={`${who} ${what}`}>{origins.line(who, what)}</span>
        ))}
        {hasNotes(notes) && (
          <span className="tried-notes">
            <NotesInOneText notes={notes} />
          </span>
        )}
      </div>
    </li>
  );
}

/** The works that the Curator tried first, once it is done with them: each picture,
 * what changed and where it came from, and its notes. */
export default function TriedWorks({
  works,
  problem,
  children,
}: TriedWorksProps) {
  const { tried } = useMessages(messages);
  const count = (status: CompleteArtwork["curation_status"]) =>
    works.filter(({ curation_status }) => curation_status === status).length;
  return (
    <section
      className="first-setup-panel"
      aria-labelledby="tried-heading"
    >
      <h2 id="tried-heading">
        {tried.title(works.length)}
      </h2>
      <p className="first-setup-hint" role="status">
        {tried.summary(count("curated"), count("unable-to-match"))}
      </p>
      {problem && <p role="alert">{problem}</p>}
      <ul className="tried-works" aria-label={tried.works}>
        {works.map((work) => (
          <TriedWork key={work.id} work={work} />
        ))}
      </ul>
      <div className="first-setup-actions">{children}</div>
    </section>
  );
}
