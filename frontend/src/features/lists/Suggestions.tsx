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

/** Why the Curator suggests an entry: what it said, or the works that it fits. */
function reasonOf(list: ListName, { reason, works }: ProposedEntry): string {
  if (reason || !works) {
    return reason;
  }
  const counted = works === 1 ? "1 work" : `${works.toLocaleString("en-US")} works`;
  if (list === "styles") {
    return `${counted} ${works === 1 ? "fits" : "fit"} none of yours well.`;
  }
  return `It fits ${counted}.`;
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
            {reasonOf(list, entry)}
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
