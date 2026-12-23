import { useState } from "react";
import EditField from "@/components/EditField";
import SavedField from "@/features/lookup/SavedField";
import type { SavedFields } from "@/features/lookup/useSavedFields";
import { AT_ONCE_CHOICES, defaultLimits, type Source } from "./api";
import Fold from "./Fold";

interface SourceLimitsProps {
  source: Source;
  fields: SavedFields;
}

/** How often Artwall asks a source, and an extra header for one of the user's own.
 * All of it is saved as it is made. */
export default function SourceLimits({ source, fields }: SourceLimitsProps) {
  const [open, setOpen] = useState(false);
  const refused = Object.keys(fields.problems).length > 0;
  if (refused && !open) {
    // What was not accepted is never hidden.
    setOpen(true);
  }

  return (
    <Fold name="How often Artwall asks" open={open} onOpenChange={setOpen}>
      <div className="source-pair">
        <SavedField
          fields={fields}
          name="per_minute"
          label="Requests per minute"
          inputMode="numeric"
        />
        <EditField
          label="At the same time"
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
            label="Requests per hour"
            inputMode="numeric"
          />
        )}
      </div>
      <p className="edit-note source-note">
        {source.limits_note}{" "}
        <button
          type="button"
          className="text-link"
          onClick={() => fields.put(defaultLimits(source))}
        >
          Restore the defaults
        </button>
      </p>
      {!source.known && (
        <>
          <div className="source-pair">
            <SavedField
              fields={fields}
              name="header_name"
              label="Extra header, if it asks for one"
              placeholder="Name, such as AIC-User-Agent"
            />
            <SavedField
              fields={fields}
              name="header_value"
              label="Its value"
              placeholder="Artwall ({contact})"
            />
          </div>
          <p className="edit-note source-note">
            {"{contact}"} becomes your contact address, or Artwall’s project
            page.
          </p>
        </>
      )}
    </Fold>
  );
}
