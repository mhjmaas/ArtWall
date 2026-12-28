import { useId, useLayoutEffect, useRef } from "react";
import EditField from "@/components/EditField";
import { useMessages } from "@/hooks/useMessages";
import { DETAILS, type ReadingField } from "./api";
import type { SourceForm } from "@/features/lookup/sources/hooks/useSourceForm";
import { messages } from "./messages";

interface SourceReadingProps {
  /** Ties the form to its Save button, which is not in it. */
  id: string;
  form: SourceForm;
}

/** Where Artwall searches a source, and which of its fields hold what. */
export default function SourceReading({ id, form }: SourceReadingProps) {
  const words = useMessages(messages).reading;
  const { source, draft, problems, saving, stops, change } = form;
  const addressHintId = useId();
  const fieldsHintId = useId();
  const formRef = useRef<HTMLFormElement>(null);

  useLayoutEffect(() => {
    if (stops > 0) {
      formRef.current
        ?.querySelector<HTMLElement>("[aria-invalid='true']")
        ?.focus();
    }
  }, [stops]);

  const field = (
    name: ReadingField,
    label: string,
    placeholder: string,
    hintId?: string,
  ) => (
    <EditField
      key={name}
      label={label}
      origin={null}
      problem={problems[name]}
      noteId={hintId}
    >
      {(control) => (
        <input
          {...control}
          className="edit-input"
          // Browsers offer saved passwords of the user for a plain one.
          type={name === "key" ? "password" : "text"}
          autoComplete={name === "key" ? "new-password" : "off"}
          autoCapitalize="off"
          spellCheck={false}
          placeholder={placeholder}
          readOnly={saving}
          value={draft[name]}
          onChange={(event) => change({ [name]: event.target.value })}
        />
      )}
    </EditField>
  );
  const hasStoredKey = source?.has_key === true;
  const keepsKey = hasStoredKey && !draft.keyRemoved;

  return (
    <form
      ref={formRef}
      id={id}
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        form.save();
      }}
    >
      <div className="source-pair">
        {field("name", words.name, words.empty.name)}
        <div>
          {field(
            "key",
            words.key,
            keepsKey ? words.keyStored : words.noKeyNeeded,
            addressHintId,
          )}
          {hasStoredKey && !draft.key && (
            <button
              type="button"
              className="text-link"
              onClick={() => change({ keyRemoved: keepsKey, key: "" })}
            >
              {keepsKey ? words.removeKey : words.keepKey}
            </button>
          )}
        </div>
      </div>
      {field(
        "search_address",
        words.searchAddress,
        "https://museum.example/search?q={query}",
        addressHintId,
      )}
      <div className="source-pair">
        {field("results_path", words.resultsPath, "data")}
        {field(
          "details_address",
          words.detailsAddress,
          words.empty.detailsAddress,
          addressHintId,
        )}
      </div>
      <p id={addressHintId} className="edit-note">
        {words.aboutAddresses}
      </p>
      <h3 className="source-heading">{words.fields}</h3>
      <div className="source-fields">
        {DETAILS.map((detail) =>
          field(
            detail,
            words.details[detail],
            words.empty.detail,
            fieldsHintId,
          ),
        )}
      </div>
      <p id={fieldsHintId} className="edit-note">
        {words.aboutFields}
      </p>
    </form>
  );
}
