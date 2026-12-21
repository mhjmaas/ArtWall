import { useId, useState } from "react";
import { tidyName } from "@/lib/searchText";
import type { ListEntry, ListName } from "./api";
import { LIST_WORDS, switchText } from "./wording";

interface EntryFormProps {
  list: ListName;
  entry: ListEntry;
  /** A new name, which may be one that the list has. */
  onRename: (name: string) => void;
  onDescribe: (description: string) => void;
  onSwitch: (curatorMayUse: boolean) => void;
  onRemove: () => void;
}

/** One entry: its name, what belongs in it, and whether the Curator may use it. */
export default function EntryForm({
  list,
  entry,
  onRename,
  onDescribe,
  onSwitch,
  onRemove,
}: EntryFormProps) {
  const [name, setName] = useState(entry.name);
  const [description, setDescription] = useState(entry.description);
  const textId = useId();

  const rename = () => {
    const tidy = tidyName(name);
    if (!tidy || tidy === entry.name) {
      setName(entry.name);
    } else {
      onRename(tidy);
    }
  };

  return (
    <div className="list-entry">
      <label className="list-label">
        Name
        <input
          className="input-field"
          autoComplete="off"
          enterKeyHint="done"
          value={name}
          onChange={(event) => setName(event.target.value)}
          onBlur={rename}
          onKeyDown={(event) => {
            if (event.nativeEvent.isComposing) {
              return;
            }
            if (event.key === "Enter") {
              event.preventDefault();
              rename();
            } else if (event.key === "Escape" && name !== entry.name) {
              event.stopPropagation();
              setName(entry.name);
            }
          }}
        />
      </label>
      <label className="list-label">
        What belongs here
        <textarea
          className="input-field list-description"
          rows={4}
          placeholder="Say it in a sentence, as you would to a person."
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          onBlur={() => {
            if (description.trim() !== entry.description) {
              onDescribe(description);
            }
          }}
        />
      </label>
      <div className="list-switch">
        <span>
          <span>The Curator may use it</span>
          <small id={textId}>{switchText(entry)}</small>
        </span>
        <button
          type="button"
          className="switch"
          role="switch"
          aria-checked={entry.curator_may_use}
          aria-label="The Curator may use it"
          aria-describedby={textId}
          onClick={() => onSwitch(!entry.curator_may_use)}
        />
      </div>
      <button type="button" className="text-link" onClick={onRemove}>
        Remove this {LIST_WORDS[list].one}
      </button>
    </div>
  );
}
