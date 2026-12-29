import { useId, useState } from "react";
import type { Artwork } from "@/lib/api";
import type { Candidate, CompleteArtwork } from "@/lib/completeArtwork";
import { useLangOf } from "@/hooks/useLangOf";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { inPlainWords, keptWords } from "@/lib/told";
import { messages, type CuratingWords } from "./messages";
import { originRows, sourceLinks } from "./origins";
import type { Curating } from "./useCurating";
import type { Translating } from "./useTranslating";

interface CuratorNotesProps {
  artwork: Artwork | CompleteArtwork;
  curating: Curating;
  translating: Translating;
  /** Open the lookup with what the Curator considered. Null while it cannot. */
  onLookItUp: (() => void) | null;
}

/** What the notes say when the Curator wrote none. */
function standingNote(
  artwork: CompleteArtwork,
  { without }: CuratingWords["notes"],
): string {
  if (artwork.kind !== "art") {
    return without.notArt;
  }
  switch (artwork.curation_status) {
    case "waiting":
      return without.waiting;
    case "checked-by-you":
      return without.checkedByYou;
    case "not-curated":
      return without.notCurated;
    default:
      return "";
  }
}

function CandidateItem({ candidate }: { candidate: Candidate }) {
  const { notes } = useMessages(messages);
  const langOf = useLangOf();
  const title = candidate.title ?? notes.untitled;
  const lang = candidate.title ? langOf(candidate.title_language) : undefined;
  const about = [candidate.artist, candidate.year, candidate.source]
    .filter((part) => part !== null)
    .join(", ");
  return (
    <li>
      {candidate.link ? (
        <a
          href={candidate.link}
          target="_blank"
          rel="noopener noreferrer"
          lang={lang}
        >
          {title}
        </a>
      ) : (
        <b lang={lang}>{title}</b>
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
  translating,
  onLookItUp,
}: CuratorNotesProps & { id: string; artwork: CompleteArtwork }) {
  const { notes, origins } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const langOf = useLangOf();
  const { served } = useLanguage();
  const { status } = curating;
  const problem = curating.problem ?? translating.problem;
  const unmatched = artwork.curation_status === "unable-to-match";
  const said = artwork.artwalls_notes;
  // Why the Curator gave up says enough where it wrote nothing.
  const note =
    artwork.curators_notes ??
    (said.length > 0 ? null : standingNote(artwork, notes));
  const rows = originRows(artwork, origins);
  const candidates = unmatched ? artwork.curator_candidates : [];
  const running = status?.running ?? false;
  const waiting =
    (status?.waiting ?? false) || artwork.curation_status === "waiting";
  const latest = status?.steps.at(-1);
  const ended = status?.ended;
  return (
    <section id={id} className="curator-notes" aria-label={notes.name}>
      {note && (
        <p
          lang={
            artwork.curators_notes
              ? langOf(artwork.texts.notes.language)
              : undefined
          }
        >
          {note}
        </p>
      )}
      {said.length > 0 && (
        <div className="artwalls-notes">
          {said.map((one) => (
            <p key={one.code}>{inPlainWords(one, shared)}</p>
          ))}
        </div>
      )}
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
          <summary>{notes.considered(candidates.length)}</summary>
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
          <summary>{notes.whatItDid}</summary>
          <ol className="curator-steps">
            {artwork.curator_steps.map((step, index) => (
              // What an earlier Artwall kept as a sentence is in English.
              <li
                key={index}
                lang={typeof step === "string" ? langOf("en") : undefined}
              >
                {keptWords(step, shared)}
              </li>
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
            {notes.openOn(name)}
          </a>
        ))}
        {unmatched && onLookItUp && (
          <button type="button" className="text-link" onClick={onLookItUp}>
            {notes.lookItUp}
          </button>
        )}
        {artwork.kind === "art" &&
          !running &&
          (waiting ? (
            <span className="curator-waiting">{notes.waiting}</span>
          ) : (
            <button
              type="button"
              className="text-link"
              onClick={curating.start}
            >
              {notes.curateAgain}
            </button>
          ))}
        {translating.asking || artwork.translation.waits ? (
          <span className="curator-waiting">{notes.waitsForTranslation}</span>
        ) : (
          artwork.translation.is_offered &&
          !running && (
            <button
              type="button"
              className="text-link"
              onClick={translating.start}
            >
              {notes.translate(served)}
            </button>
          )
        )}
      </div>
      {/* Always there, so that a new text in it is announced. */}
      <p role="status" className="curator-progress">
        {running
          ? notes.looking(latest ? inPlainWords(latest, shared) : null)
          : (problem ?? (ended && inPlainWords(ended.message, shared)))}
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
