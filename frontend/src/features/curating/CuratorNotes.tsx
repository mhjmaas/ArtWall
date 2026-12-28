import { useId, useState } from "react";
import type { Artwork } from "@/lib/api";
import type { Candidate, CompleteArtwork } from "@/lib/completeArtwork";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { inPlainWords } from "@/lib/told";
import { messages } from "./messages";
import { originRows, sourceLinks } from "./origins";
import type { Curating } from "./useCurating";

interface CuratorNotesProps {
  artwork: Artwork | CompleteArtwork;
  curating: Curating;
  /** Open the lookup with what the Curator considered. Null while it cannot. */
  onLookItUp: (() => void) | null;
}

/** What the notes say when the Curator wrote none. */
function standingNote(artwork: CompleteArtwork): string {
  if (artwork.kind !== "art") {
    return "The Curator only looks at art, so it leaves this work alone.";
  }
  switch (artwork.curation_status) {
    case "waiting":
      return "The Curator has not looked at this work yet. It is in the queue.";
    case "checked-by-you":
      return "You changed or confirmed these details. The Curator never changes what you filled in.";
    case "not-curated":
      return "The Curator has not looked at this work yet.";
    default:
      return "";
  }
}

function works(count: number): string {
  return count === 1 ? "1 work" : `${count} works`;
}

function CandidateItem({ candidate }: { candidate: Candidate }) {
  const title = candidate.title ?? "Untitled";
  const about = [candidate.artist, candidate.year, candidate.source]
    .filter((part) => part !== null)
    .join(", ");
  return (
    <li>
      {candidate.link ? (
        <a href={candidate.link} target="_blank" rel="noopener noreferrer">
          {title}
        </a>
      ) : (
        <b>{title}</b>
      )}
      <span>
        {about}
        {candidate.why && ` · ${candidate.why}`}
      </span>
    </li>
  );
}

/** What the Curator did with the work, and doing it again. */
function NotesBody({
  id,
  artwork,
  curating,
  onLookItUp,
}: CuratorNotesProps & { id: string; artwork: CompleteArtwork }) {
  const { notes } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const { status, problem } = curating;
  const unmatched = artwork.curation_status === "unable-to-match";
  const note = artwork.curators_notes ?? standingNote(artwork);
  const rows = originRows(artwork);
  const candidates = unmatched ? artwork.curator_candidates : [];
  const running = status?.running ?? false;
  const waiting =
    (status?.waiting ?? false) || artwork.curation_status === "waiting";
  const latest = status?.steps.at(-1);
  return (
    <section id={id} className="curator-notes" aria-label={notes.name}>
      {note && <p>{note}</p>}
      {rows.length > 0 && (
        <dl>
          {rows.map(({ who, what }) => (
            <div key={`${who} ${what}`}>
              <dt>{who}</dt>
              <dd>{what}</dd>
            </div>
          ))}
        </dl>
      )}
      {candidates.length > 0 && (
        <details className="curator-more">
          <summary>It considered {works(candidates.length)}</summary>
          <ul className="curator-candidates">
            {candidates.map((candidate, index) => (
              // The same result may come from two searches.
              <CandidateItem key={`${candidate.link}-${index}`} candidate={candidate} />
            ))}
          </ul>
        </details>
      )}
      {artwork.curator_steps.length > 0 && (
        <details className="curator-more">
          <summary>What it did</summary>
          <ol className="curator-steps">
            {artwork.curator_steps.map((step, index) => (
              <li key={index}>{inPlainWords(step, shared)}</li>
            ))}
          </ol>
        </details>
      )}
      <div className="curator-actions">
        {sourceLinks(artwork).map(({ name, link }) => (
          <a
            key={link}
            href={link}
            className="text-link"
            target="_blank"
            rel="noopener noreferrer"
          >
            Open on {name}
          </a>
        ))}
        {unmatched && onLookItUp && (
          <button type="button" className="text-link" onClick={onLookItUp}>
            Look it up yourself
          </button>
        )}
        {artwork.kind === "art" &&
          !running &&
          (waiting ? (
            <span className="curator-waiting">Waiting in the queue</span>
          ) : (
            <button
              type="button"
              className="text-link"
              onClick={curating.start}
            >
              Curate again
            </button>
          ))}
      </div>
      {/* Always there, so that a new text in it is announced. */}
      <p role="status" className="curator-progress">
        {running
          ? `The Curator is looking at this work…${latest ? ` ${inPlainWords(latest, shared)}` : ""}`
          : (problem ?? status?.ended?.message)}
      </p>
    </section>
  );
}

/** The Curator's notes on the label: the curation status, and what it did. */
export default function CuratorNotes(props: CuratorNotesProps) {
  const { notes } = useMessages(messages);
  const { statuses } = useMessages(sharedMessages).labels;
  const [open, setOpen] = useState(false);
  const notesId = useId();
  const { artwork } = props;
  // The status and the notes are not on the wall, and arrive a little later.
  if (!("curation_status" in artwork)) {
    return null;
  }
  const status = props.curating.status?.waiting
    ? "waiting"
    : artwork.curation_status;
  return (
    <>
      <div className="mt-3 flex items-center justify-between gap-4 border-t border-label-line">
        <button
          type="button"
          className="flex h-11.5 shrink-0 cursor-pointer items-center gap-2.5 pb-px font-semibold text-(--surface-soft) hover:text-(--surface-ink)"
          aria-expanded={open}
          aria-controls={notesId}
          onClick={() => setOpen(!open)}
        >
          {notes.button}
          <svg
            viewBox="0 0 16 16"
            className={`size-3.5 ${open ? "rotate-180" : ""}`}
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <path d="M2 5l6 6 6-6" />
          </svg>
        </button>
        <div className="py-1.5 text-right leading-[1.3]">
          <span
            className={`curation-status ${status === "unable-to-match" ? "curation-status-unmatched" : ""}`}
          >
            {statuses[status]}
          </span>
          {artwork.match_not_confirmed && (
            <span className="match-not-confirmed">
              {statuses["match-not-confirmed"]}
            </span>
          )}
        </div>
      </div>
      <div
        className="expandable"
        data-open={open || undefined}
        aria-hidden={!open}
      >
        <div>
          <NotesBody {...props} id={notesId} artwork={artwork} />
        </div>
      </div>
    </>
  );
}
