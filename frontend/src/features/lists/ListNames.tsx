import { useState } from "react";
import { nameKey, tidyName } from "@/lib/searchText";
import type { ListEntry, ListName } from "./api";
import { COLLECTION_IDEAS, count, LIST_WORDS } from "./wording";

interface ListNamesProps {
  list: ListName;
  entries: ListEntry[];
  /** The key of the name that is chosen. */
  chosen: string | null;
  onChoose: (entry: ListEntry) => void;
  /** A name that the list does not have yet. */
  onAdd: (name: string) => void;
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
  onScratch,
  onStarter,
}: ListNamesProps) {
  const [typed, setTyped] = useState("");
  const words = LIST_WORDS[list];
  const addWhat = `Add a ${words.one}`;

  const add = () => {
    const name = tidyName(typed);
    if (!name) {
      return;
    }
    const listed = entries.find((entry) => nameKey(entry.name) === nameKey(name));
    if (listed) {
      onChoose(listed);
    } else {
      onAdd(name);
    }
    setTyped("");
  };

  return (
    <div>
      {entries.length > 0 ? (
        <ul className="list-names" aria-label={words.name}>
          {entries.map((entry) => (
            <li key={nameKey(entry.name)}>
              <button
                type="button"
                aria-pressed={nameKey(entry.name) === chosen}
                onClick={() => onChoose(entry)}
              >
                <span className="list-name">
                  <b>{entry.name}</b>
                  {entry.from_files && <small>From your files</small>}
                </span>
                <span className="list-count">{count(entry.count)}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="list-empty">
          {list === "collections"
            ? `No collections yet. A collection is your own choice of works, such as ${COLLECTION_IDEAS}.`
            : `No ${words.name.toLowerCase()} yet. Add your own, or bring back the starter lists.`}
        </p>
      )}
      <input
        className="input-field list-add"
        aria-label={addWhat}
        placeholder={addWhat}
        autoComplete="off"
        enterKeyHint="done"
        value={typed}
        onChange={(event) => setTyped(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.nativeEvent.isComposing) {
            event.preventDefault();
            add();
          }
        }}
      />
      <div className="list-actions">
        <button type="button" className="text-link" onClick={onScratch}>
          Start from scratch
        </button>
        <button type="button" className="text-link" onClick={onStarter}>
          Bring back the starter lists
        </button>
      </div>
    </div>
  );
}
