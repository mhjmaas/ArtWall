import { useId, useLayoutEffect, useRef } from "react";
import EditField from "@/components/EditField";
import { DETAILS, type ReadingField } from "./api";
import type { SourceForm } from "@/features/lookup/sources/hooks/useSourceForm";

interface SourceReadingProps {
  /** Ties the form to its Save button, which is not in it. */
  id: string;
  form: SourceForm;
}

/** Where Artwall searches a source, and which of its fields hold what. */
export default function SourceReading({ id, form }: SourceReadingProps) {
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
        {field("name", "Name", "The name of the museum")}
        <div>
          {field(
            "key",
            "API key, if it needs one",
            keepsKey ? "A key is stored" : "No key needed",
            addressHintId,
          )}
          {hasStoredKey && !draft.key && (
            <button
              type="button"
              className="text-link"
              onClick={() => change({ keyRemoved: keepsKey, key: "" })}
            >
              {keepsKey ? "Remove the stored key" : "Keep the stored key"}
            </button>
          )}
        </div>
      </div>
      {field(
        "search_address",
        "Search address",
        "https://museum.example/search?q={query}",
        addressHintId,
      )}
      <div className="source-pair">
        {field("results_path", "Results are listed in", "data")}
        {field(
          "details_address",
          "Details address, if separate",
          "Same as search",
          addressHintId,
        )}
      </div>
      <p id={addressHintId} className="edit-note">
        In an address, {"{query}"} stands for the words to search for, {"{id}"}{" "}
        for the ID of a result, and {"{key}"} for the API key. A key without a
        place there is sent as the header X-Api-Key.
      </p>
      <h3 className="source-heading">Which of its fields to use</h3>
      <div className="source-fields">
        {DETAILS.map(({ id: detail, name }) =>
          field(detail, name, "Not provided", fieldsHintId),
        )}
      </div>
      <p id={fieldsHintId} className="edit-note">
        A field, a path such as tags[].term, or an address with fields in it,
        such as https://museum.example/{"{image_id}"}.jpg.
      </p>
    </form>
  );
}
