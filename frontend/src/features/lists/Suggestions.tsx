import { nameKey } from "@/lib/searchText";
import type { ListName } from "./api";
import type { ProposedEntry } from "./proposalApi";
import { LIST_WORDS } from "./wording";

interface SuggestionsProps {
  list: ListName;
  suggestions: ProposedEntry[];
  onAdd: (entry: ProposedEntry) => void;
  onDismiss: (entry: ProposedEntry) => void;
}

/** What later suggestions of the Curator add to a list, until the user decides. */
export default function Suggestions({
  list,
  suggestions,
  onAdd,
  onDismiss,
}: SuggestionsProps) {
  if (!suggestions.length) {
    return null;
  }
  return (
    <ul className="proposal-suggestions" aria-label="The Curator’s suggestions">
      {suggestions.map((entry) => (
        <li key={nameKey(entry.name)} className="proposal-note">
          <p>
            <b>
              The Curator suggests a {LIST_WORDS[list].one}: {entry.name}.
            </b>{" "}
            {entry.reason}
          </p>
          <button type="button" className="text-link" onClick={() => onAdd(entry)}>
            Add it
          </button>
          <button
            type="button"
            className="text-link"
            onClick={() => onDismiss(entry)}
          >
            No, thanks
          </button>
        </li>
      ))}
    </ul>
  );
}
