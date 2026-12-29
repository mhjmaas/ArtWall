import { useId, type ReactNode } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";

/** Where a value came from, as the form shows it. */
export interface ShownOrigin {
  name: string;
  /** The source's own page about the artwork. */
  link?: string;
  /** The name with the language of the text, when that is worth telling. */
  inLanguage?: (cutOff: (name: string) => ReactNode) => ReactNode;
  /** It already stands under the field, so it is only for a screen reader. */
  hidden?: boolean;
}

/** What a control needs to belong to its field. */
export interface FieldControl {
  id: string;
  "aria-describedby": string | undefined;
  "aria-invalid": boolean;
}

interface EditFieldProps {
  label: string;
  /** Where the value came from. */
  origin: ShownOrigin | null;
  problem: ReactNode;
  /** There is a problem that is told somewhere else. */
  invalid?: boolean;
  /** What explains the field, somewhere else on the page. */
  noteId?: string;
  /** The label names a group of controls, and not a single one. */
  group?: boolean;
  /** What a source has for it, right under the control. */
  found?: ReactNode;
  children: (control: FieldControl) => ReactNode;
}

function OriginName({ name, inLanguage }: ShownOrigin) {
  return inLanguage ? (
    <span className="edit-origin-in-language">
      {inLanguage((cut) => (
        <span className="truncate">{cut}</span>
      ))}
    </span>
  ) : (
    name
  );
}

/** One field of the form, with its label, the origin of its value, and a problem. */
export default function EditField({
  label,
  origin,
  problem,
  invalid = false,
  noteId,
  group = false,
  found,
  children,
}: EditFieldProps) {
  const { from, opensInNewTab } = useMessages(sharedMessages).forms;
  const id = useId();
  const originId = `${id}-origin`;
  const problemId = `${id}-problem`;
  const described = [
    problem && problemId,
    origin && originId,
    noteId,
  ].filter(Boolean);
  return (
    <div
      className="edit-field"
      role={group ? "group" : undefined}
      aria-labelledby={group ? `${id}-label` : undefined}
    >
      <div className="edit-field-head">
        <label id={`${id}-label`} htmlFor={id}>
          {label}
        </label>
        {origin && (
          <span id={originId} className={origin.hidden ? "sr-only" : "edit-origin"}>
            <span className="sr-only">{from} </span>
            {origin.link ? (
              <a
                href={origin.link}
                target="_blank"
                rel="noopener noreferrer"
                title={opensInNewTab(origin.name)}
              >
                <OriginName {...origin} />
              </a>
            ) : (
              <OriginName {...origin} />
            )}
          </span>
        )}
      </div>
      {children({
        id,
        "aria-describedby": described.join(" ") || undefined,
        "aria-invalid": invalid || problem !== undefined,
      })}
      {found}
      {problem && (
        <p id={problemId} className="edit-problem">
          {problem}
        </p>
      )}
    </div>
  );
}
