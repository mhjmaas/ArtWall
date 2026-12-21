import type { ProposedEntry } from "./proposalApi";

/** An entry of the suggestion, with what the user made of it. */
export interface ReviewedEntry {
  id: string;
  proposed: ProposedEntry;
  name: string;
  description: string;
  keep: boolean;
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
                {proposed.starter ? "Starter" : "New"}
              </em>
            </b>
            <small>{proposed.reason}</small>
          </span>
        </label>
        <button
          type="button"
          className="text-link"
          aria-expanded={editing}
          onClick={() => onEdit(!editing)}
        >
          {editing ? "Done" : "Edit"}
        </button>
      </div>
      {editing && (
        <div className="proposal-edit">
          <label className="list-label">
            Name
            <input
              className="input-field"
              value={entry.name}
              autoComplete="off"
              onChange={(event) => onChange({ name: event.target.value })}
            />
          </label>
          <label className="list-label">
            What belongs here
            <textarea
              className="input-field list-description"
              rows={3}
              value={entry.description}
              placeholder="Say it in a sentence, as you would to a person."
              onChange={(event) => onChange({ description: event.target.value })}
            />
          </label>
        </div>
      )}
    </li>
  );
}
