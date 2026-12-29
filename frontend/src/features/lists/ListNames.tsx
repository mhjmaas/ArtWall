import { useId, useRef, useState } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { nameKey, tidyName } from "@/lib/searchText";
import { inPlainWords } from "@/lib/told";
import type { ListEntry, ListName } from "./api";
import FieldProblem, { withProblem } from "./FieldProblem";
import { messages } from "./messages";
import type { Refused } from "./useRefused";

interface ListNamesProps {
  list: ListName;
  entries: ListEntry[];
  /** The ID of the entry that is chosen. */
  chosen: number | null;
  onChoose: (entry: ListEntry) => void;
  /** Add a name that the list does not have yet, and tell whether it was added. */
  onAdd: (name: string) => Promise<boolean>;
  /** The last name that could not be added, for what is wrong with it. */
  refused: Refused | undefined;
  onScratch: () => void;
  onStarter: () => void;
}

/** The names of one list, with how many works have each, and adding one. */
export default function ListNames({
  list,
  entries,
  chosen,
  onChoose,
  onAdd,
  refused,
  onScratch,
  onStarter,
}: ListNamesProps) {
  const [typed, setTyped] = useState(refused?.typed ?? "");
  const addingRef = useRef(false);
  const words = useMessages(messages);
  const langOf = useLangOf();
  const shared = useMessages(sharedMessages);
  const problemId = useId();
  const problem =
    refused && refused.typed === tidyName(typed)
      ? inPlainWords(refused.told, shared)
      : undefined;

  const add = async () => {
    const name = tidyName(typed);
    if (!name || addingRef.current) {
      return;
    }
    const listed = entries.find((entry) => nameKey(entry.name) === nameKey(name));
    if (listed) {
      onChoose(listed);
      setTyped("");
      return;
    }
    addingRef.current = true;
    const added = await onAdd(name);
    addingRef.current = false;
    if (added) {
      // What was typed since is for the next one.
      setTyped((latest) => (tidyName(latest) === name ? "" : latest));
    }
  };

  return (
    <div>
      {entries.length > 0 ? (
        <ul className="list-names" aria-label={words.names[list]}>
          {entries.map((entry) => (
            <li key={entry.id}>
              <button
                type="button"
                aria-pressed={entry.id === chosen}
                onClick={() => onChoose(entry)}
              >
                <span className="list-name">
                  <b lang={langOf(entry.language)}>{entry.name}</b>
                  {entry.other_name && (
                    <small lang={langOf(entry.other_name.language)}>
                      {entry.other_name.name}
                    </small>
                  )}
                  {entry.from_files && <small>{words.fromFiles}</small>}
                  {entry.language && (
                    <small>{words.inLanguage(entry.language)}</small>
                  )}
                </span>
                <span className="list-count">{words.count(entry.count)}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="list-empty">{words.empty[list]}</p>
      )}
      <input
        {...withProblem(problemId, problem)}
        className="input-field list-add"
        aria-label={words.add[list]}
        placeholder={words.add[list]}
        autoComplete="off"
        enterKeyHint="done"
        value={typed}
        onChange={(event) => setTyped(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.nativeEvent.isComposing) {
            event.preventDefault();
            void add();
          }
        }}
      />
      <FieldProblem id={problemId} problem={problem} />
      <div className="list-actions">
        <button type="button" className="text-link" onClick={onScratch}>
          {words.fromScratch}
        </button>
        <button type="button" className="text-link" onClick={onStarter}>
          {words.bringBack}
        </button>
      </div>
    </div>
  );
}
