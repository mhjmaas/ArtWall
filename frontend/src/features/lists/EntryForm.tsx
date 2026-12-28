import { useId, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { tidyName } from "@/lib/searchText";
import type { ListEntry, ListName } from "./api";
import { messages } from "./messages";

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
  const words = useMessages(messages).entry;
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
        {words.name}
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
        {words.description}
        <textarea
          className="input-field list-description"
          rows={4}
          placeholder={words.descriptionExample}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          onBlur={() => {
            if (description.trim() !== entry.description) {
              onDescribe(description);
            }
          }}
        />
      </label>
      <div className="switch-row">
        <span>
          <span>{words.curatorMayUse}</span>
          <small id={textId}>{words.switched(entry)}</small>
        </span>
        <button
          type="button"
          className="switch"
          role="switch"
          aria-checked={entry.curator_may_use}
          aria-label={words.curatorMayUse}
          aria-describedby={textId}
          onClick={() => onSwitch(!entry.curator_may_use)}
        />
      </div>
      <button type="button" className="text-link" onClick={onRemove}>
        {words.remove[list]}
      </button>
    </div>
  );
}
