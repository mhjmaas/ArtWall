import { useId, useState } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { tidyName } from "@/lib/searchText";
import { inPlainWords } from "@/lib/told";
import type { ListEntry, ListName } from "./api";
import FieldProblem, { withProblem } from "./FieldProblem";
import { messages } from "./messages";
import type { Refused, TypedField, TypedText } from "./useRefused";

interface EntryFormProps {
  list: ListName;
  entry: ListEntry;
  /** A new name, which may be one that the list has. Tells whether it was saved. */
  onRename: (name: TypedText) => Promise<boolean>;
  onDescribe: (description: TypedText) => Promise<boolean>;
  /** What was typed and not accepted, for what is wrong with it. */
  refused: Partial<Record<TypedField, Refused>>;
  /** The field is as it is stored again. */
  onForget: (field: TypedField) => void;
  onSwitch: (curatorMayUse: boolean) => void;
  onRemove: () => void;
}

const textOf = (refused: Refused | undefined): TypedText | null =>
  refused ? { text: refused.typed, language: refused.language } : null;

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
  const { served } = useLanguage();
  const langOf = useLangOf();
  // Null while a field is as it is stored, so that it follows a switch to another
  // language. What is typed stays, and is saved in the language that it was typed in.
  const [typedName, setTypedName] = useState(textOf(refused.name));
  const [typedDescription, setTypedDescription] = useState(
    textOf(refused.description),
  );
  const name = typedName?.text ?? entry.name;
  const description = typedDescription?.text ?? entry.description;
  const typing =
    (text: string) =>
    (latest: TypedText | null): TypedText => ({
      text,
      language: latest?.language ?? served,
    });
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

  // The other texts are told for the language that Artwall is in now.
  const emptiedHere =
    !description.trim() &&
    entry.other_descriptions.length > 0 &&
    (typedDescription?.language ?? served) === served;

  const resetName = () => {
    setTypedName(null);
    onForget("name");
  };

  const rename = () => {
    const tidy = tidyName(name);
    if (!typedName || !tidy || tidy === entry.name) {
      resetName();
      return;
    }
    void onRename({ ...typedName, text: tidy }).then((saved) => {
      if (saved) {
        setTypedName((latest) => (latest === typedName ? null : latest));
      }
    });
  };

  const describe = () => {
    if (!typedDescription || description.trim() === entry.description) {
      setTypedDescription(null);
      onForget("description");
      return;
    }
    void onDescribe(typedDescription).then((saved) => {
      if (saved) {
        setTypedDescription((latest) =>
          latest === typedDescription ? null : latest,
        );
      }
    });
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
          lang={typedName ? undefined : langOf(entry.language)}
          onChange={(event) => setTypedName(typing(event.target.value))}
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
          lang={
            typedDescription ? undefined : langOf(entry.description_language)
          }
          onChange={(event) => setTypedDescription(typing(event.target.value))}
          onBlur={describe}
        />
      </label>
      <FieldProblem id={descriptionProblemId} problem={descriptionProblem} />
      <div role="status">
        {emptiedHere && (
          <p className="list-emptied">
            {shared.forms.emptied(served, entry.other_descriptions)}
          </p>
        )}
      </div>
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
