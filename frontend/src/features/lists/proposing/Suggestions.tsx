import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { nameKey } from "@/lib/searchText";
import type { ListName } from "@/features/lists/api";
import type { ProposedEntry } from "./api";
import { messages } from "@/features/lists/messages";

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
  const words = useMessages(messages).suggestions;
  const langOf = useLangOf();
  if (!suggestions.length) {
    return null;
  }
  return (
    <ul className="proposal-suggestions" aria-label={words.name}>
      {suggestions.map((entry) => (
        <li key={nameKey(entry.first_name)} className="list-note">
          <p>
            <b>
              {words.suggests[list](entry.name, (name) => (
                <span lang={entry.starter ? undefined : langOf(entry.language)}>{name}</span>
              ))}
            </b>{" "}
            {/* What the Curator said, or else the works that it fits. */}
            {entry.reason ? (
              <span lang={langOf(entry.reason_language)}>{entry.reason}</span>
            ) : (
              entry.works > 0 && words.fits(list, entry.works)
            )}
          </p>
          <button type="button" className="text-link" onClick={() => onAdd(entry)}>
            {words.add}
          </button>
          <button
            type="button"
            className="text-link"
            onClick={() => onDismiss(entry)}
          >
            {words.dismiss}
          </button>
        </li>
      ))}
    </ul>
  );
}
