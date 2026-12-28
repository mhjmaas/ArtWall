import { useId, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { tidyName } from "@/lib/searchText";
import { inPlainWords } from "@/lib/told";
import type { ListEntry, ListName } from "./api";
import FieldProblem, { withProblem } from "./FieldProblem";
import { messages } from "./messages";
import type { Refused, TypedField } from "./useRefused";

interface EntryFormProps {
  list: ListName;
  entry: ListEntry;
  /** A new name, which may be one that the list has. */
  onRename: (name: string) => void;
  onDescribe: (description: string) => void;
  /** What was typed and not accepted, for what is wrong with it. */
  refused: Partial<Record<TypedField, Refused>>;
  /** The field is as it is stored again. */
  onForget: (field: TypedField) => void;
  onSwitch: (curatorMayUse: boolean) => void;
  onRemove: () => void;
}

/** One entry: its name, what belongs in it, and whether the Curator may use it. */
export default function EntryForm({
  list,
  entry,
  onRename,
  onDescribe,
  refused,
  onForget,
  onSwitch,
  onRemove,
}: EntryFormProps) {
  const words = useMessages(messages).entry;
  const shared = useMessages(sharedMessages);
  const [name, setName] = useState(refused.name?.typed ?? entry.name);
  const [description, setDescription] = useState(
    refused.description?.typed ?? entry.description,
  );
  const textId = useId();
  const nameProblemId = useId();
  const descriptionProblemId = useId();
  /** What is wrong with a field, while it still has what was not accepted. */
  const problemOf = (field: TypedField, typed: string) => {
    const one = refused[field];
    return one?.typed === typed ? inPlainWords(one.told, shared) : undefined;
  };
  const nameProblem = problemOf("name", tidyName(name));
  const descriptionProblem = problemOf("description", description);

  const resetName = () => {
    setName(entry.name);
    onForget("name");
  };

  const rename = () => {
    const tidy = tidyName(name);
    if (!tidy || tidy === entry.name) {
      resetName();
    } else {
      onRename(tidy);
    }
  };

  return (
    <div className="list-entry">
      <label className="list-label">
        {words.name}
        <input
          {...withProblem(nameProblemId, nameProblem)}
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
              resetName();
            }
          }}
        />
      </label>
      <FieldProblem id={nameProblemId} problem={nameProblem} />
      <label className="list-label">
        {words.description}
        <textarea
          {...withProblem(descriptionProblemId, descriptionProblem)}
          className="input-field list-description"
          rows={4}
          placeholder={words.descriptionExample}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          onBlur={() => {
            if (description.trim() !== entry.description) {
              onDescribe(description);
            } else {
              onForget("description");
            }
          }}
        />
      </label>
      <FieldProblem id={descriptionProblemId} problem={descriptionProblem} />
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
