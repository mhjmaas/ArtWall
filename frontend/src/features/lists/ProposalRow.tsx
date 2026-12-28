import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";
import type { ProposedEntry } from "./proposalApi";

/** An entry of the suggestion, with what the user made of it. */
export interface ReviewedEntry {
  id: string;
  proposed: ProposedEntry;
  name: string;
  description: string;
  keep: boolean;
  /** The Curator left it out, and the user wants it after all. */
  isPutBack: boolean;
}

interface ProposalRowProps {
  entry: ReviewedEntry;
  editing: boolean;
  onChange: (change: Partial<ReviewedEntry>) => void;
  onEdit: (editing: boolean) => void;
}

/** One entry of the suggestion: keep it or not, and change its name and words. */
export default function ProposalRow({
  entry,
  editing,
  onChange,
  onEdit,
}: ProposalRowProps) {
  const { entry: entryWords, review } = useMessages(messages);
  const { proposed } = entry;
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
              <span>{entry.name}</span>{" "}
              <em data-new={!proposed.starter || undefined}>
                {proposed.starter ? review.starter : review.new}
              </em>
            </b>
            <small>{entry.isPutBack ? review.reasonPutBack : proposed.reason}</small>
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
              className="input-field"
              value={entry.name}
              autoComplete="off"
              onChange={(event) => onChange({ name: event.target.value })}
            />
          </label>
          <label className="list-label">
            {entryWords.description}
            <textarea
              className="input-field list-description"
              rows={3}
              value={entry.description}
              placeholder={entryWords.descriptionExample}
              onChange={(event) => onChange({ description: event.target.value })}
            />
          </label>
        </div>
      )}
    </li>
  );
}
