import { useId, useState, type ReactNode } from "react";
import EditField from "@/components/EditField";
import {
  AT_ONCE_CHOICES,
  defaultLimits,
  type SourceTextField,
} from "./api";
import type { SourceForm } from "@/features/lookup/sources/hooks/useSources";

const PART = ["per_minute", "at_once", "per_hour", "header_name", "header_value"];

interface SourceLimitsProps {
  form: SourceForm;
  /** A text field of the form, with its label and placeholder. */
  field: (name: SourceTextField, label: string, placeholder: string) => ReactNode;
}

/** How often Artwall asks the source, and an extra header for one of the user's own. */
export default function SourceLimits({ form, field }: SourceLimitsProps) {
  const { source, draft, problems, saving, change } = form;
  const [opened, setOpened] = useState(false);
  const partId = useId();
  const known = source?.known === true;
  // A problem in it is never hidden.
  const open = opened || PART.some((name) => problems[name] !== undefined);

  return (
    <>
      <button
        type="button"
        className="source-more"
        aria-expanded={open}
        aria-controls={partId}
        onClick={() => setOpened(!open)}
      >
        More settings
        <svg
          viewBox="0 0 16 16"
          className={`size-3.5 ${open ? "rotate-180" : ""}`}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path d="M2 5l6 6 6-6" />
        </svg>
      </button>
      <div id={partId} hidden={!open}>
        {open && (
          <>
            <div className="source-pair">
              {field("per_minute", "Requests per minute", "60")}
              <EditField
                label="At the same time"
                origin={null}
                problem={problems.at_once}
              >
                {(control) => (
                  <select
                    {...control}
                    className="edit-input select-field"
                    disabled={saving}
                    value={draft.at_once}
                    onChange={(event) => change({ at_once: event.target.value })}
                  >
                    {AT_ONCE_CHOICES.map((choice) => (
                      <option key={choice} value={choice}>
                        {choice}
                      </option>
                    ))}
                  </select>
                )}
              </EditField>
              {source?.per_hour && field("per_hour", "Requests per hour", "400")}
            </div>
            <p className="edit-note source-note">
              {source?.limits_note ??
                "Artwall does not know this source’s limit, so it starts carefully."}{" "}
              <button
                type="button"
                className="text-link"
                onClick={() => change(defaultLimits(source))}
              >
                Restore the defaults
              </button>
            </p>
            {!known && (
              <>
                <div className="source-pair">
                  {field(
                    "header_name",
                    "Extra header, if it asks for one",
                    "Name, such as AIC-User-Agent",
                  )}
                  {field("header_value", "Its value", "Artwall ({contact})")}
                </div>
                <p className="edit-note source-note">
                  {"{contact}"} becomes your contact address, or Artwall’s
                  project page.
                </p>
              </>
            )}
          </>
        )}
      </div>
    </>
  );
}
