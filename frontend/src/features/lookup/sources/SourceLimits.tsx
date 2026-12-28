import { useState } from "react";
import EditField from "@/components/EditField";
import { useMessages } from "@/hooks/useMessages";
import SavedField from "@/features/lookup/SavedField";
import type { SavedFields } from "@/features/lookup/useSavedFields";
import { AT_ONCE_CHOICES, defaultLimits, type Source } from "./api";
import Fold from "./Fold";
import { sharedMessages } from "@/lib/language/messages";
import { inPlainWords } from "@/lib/told";
import { messages } from "./messages";

interface SourceLimitsProps {
  source: Source;
  fields: SavedFields;
}

/** How often Artwall asks a source, and an extra header for one of the user's own.
 * All of it is saved as it is made. */
export default function SourceLimits({ source, fields }: SourceLimitsProps) {
  const words = useMessages(messages).limits;
  const shared = useMessages(sharedMessages);
  const [open, setOpen] = useState(false);
  const refused = Object.keys(fields.problems).length > 0;
  if (refused && !open) {
    // What was not accepted is never hidden.
    setOpen(true);
  }

  return (
    <Fold name={words.title} open={open} onOpenChange={setOpen}>
      <div className="source-pair">
        <SavedField
          fields={fields}
          name="per_minute"
          label={words.perMinute}
          inputMode="numeric"
        />
        <EditField
          label={words.atOnce}
          origin={null}
          problem={fields.problems.at_once}
        >
          {(control) => (
            <select
              {...control}
              className="edit-input select-field"
              value={fields.values.at_once}
              onChange={(event) => fields.put({ at_once: event.target.value })}
            >
              {AT_ONCE_CHOICES.map((choice) => (
                <option key={choice} value={choice}>
                  {choice}
                </option>
              ))}
            </select>
          )}
        </EditField>
        {source.per_hour !== null && (
          <SavedField
            fields={fields}
            name="per_hour"
            label={words.perHour}
            inputMode="numeric"
          />
        )}
      </div>
      <p className="edit-note source-note">
        {inPlainWords(source.limits_note, shared)}{" "}
        <button
          type="button"
          className="text-link"
          onClick={() => fields.put(defaultLimits(source))}
        >
          {words.restore}
        </button>
      </p>
      {!source.known && (
        <>
          <div className="source-pair">
            <SavedField
              fields={fields}
              name="header_name"
              label={words.header}
              placeholder={words.headerExample}
            />
            <SavedField
              fields={fields}
              name="header_value"
              label={words.headerValue}
              placeholder="Artwall ({contact})"
            />
          </div>
          <p className="edit-note source-note">{words.aboutHeader}</p>
        </>
      )}
    </Fold>
  );
}
