import { useId } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { inWords } from "@/lib/requestErrors";
import type { Told } from "@/lib/told";
import FieldProblem, { withProblem } from "@/features/lists/FieldProblem";
import { messages } from "@/features/lists/messages";
import type { ProposedEntry } from "./api";

/** An entry of the suggestion, with what the user made of it. */
export interface ReviewedEntry {
  id: string;
  proposed: ProposedEntry;
  name: string;
  description: string;
  keep: boolean;
  /** The Curator left it out, and the user wants it after all. */
  isPutBack: boolean;
  /** What is wrong with its fields, until they change. */
  refused: Partial<Record<string, Told>>;
}

interface ProposalRowProps {
  entry: ReviewedEntry;
  /** That of the proposal. */
  language: string;
  editing: boolean;
  onChange: (change: Partial<ReviewedEntry>) => void;
  onEdit: (editing: boolean) => void;
}

/** One entry of the suggestion: keep it or not, and change its name and words. */
export default function ProposalRow({
  entry,
  language,
  editing,
  onChange,
  onEdit,
}: ProposalRowProps) {
  const { entry: entryWords, review } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const nameProblemId = useId();
  const descriptionProblemId = useId();
  const problems = inWords(entry.refused, shared);
  const { proposed } = entry;
  const langOf = useLangOf();
  // What the user types is in the language of the page, as far as anybody knows.
  const langOfName =
    entry.name === proposed.name
      ? langOf(proposed.starter ? language : proposed.language)
      : undefined;
  return (
    <li className="proposal-row" data-left={!entry.keep || undefined}>
      <div className="proposal-line">
        <label className="proposal-keep">
          <input
            type="checkbox"
            checked={entry.keep}
            onChange={(event) => onChange({ keep: event.target.checked })}
          />
          <span>
            <b>
              <span lang={langOfName}>{entry.name}</span>{" "}
              <em data-new={!proposed.starter || undefined}>
                {proposed.starter ? review.starter : review.new}
              </em>
            </b>
            {entry.isPutBack ? (
              <small>{review.reasonPutBack}</small>
            ) : (
              <small lang={langOf(proposed.reason_language)}>{proposed.reason}</small>
            )}
          </span>
        </label>
        <button
          type="button"
          className="text-link"
          aria-expanded={editing}
          onClick={() => onEdit(!editing)}
        >
          {editing ? review.done : review.edit}
        </button>
      </div>
      {editing && (
        <div className="proposal-edit">
          <label className="list-label">
            {entryWords.name}
            <input
              {...withProblem(nameProblemId, problems.name)}
              className="input-field"
              lang={langOfName}
              value={entry.name}
              autoComplete="off"
              onChange={(event) =>
                onChange({
                  name: event.target.value,
                  refused: { ...entry.refused, name: undefined },
                })
              }
            />
          </label>
          <FieldProblem id={nameProblemId} problem={problems.name} />
          <label className="list-label">
            {entryWords.description}
            <textarea
              {...withProblem(descriptionProblemId, problems.description)}
              className="input-field list-description"
              rows={3}
              lang={
                entry.description === proposed.description
                  ? langOf(proposed.language)
                  : undefined
              }
              value={entry.description}
              placeholder={entryWords.descriptionExample}
              onChange={(event) =>
                onChange({
                  description: event.target.value,
                  refused: { ...entry.refused, description: undefined },
                })
              }
            />
          </label>
          <FieldProblem
            id={descriptionProblemId}
            problem={problems.description}
          />
        </div>
      )}
    </li>
  );
}
