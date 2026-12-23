import type { ComponentProps } from "react";
import EditField from "@/components/EditField";
import type { SavedFields } from "./useSavedFields";

interface SavedFieldProps
  extends Pick<
    ComponentProps<"input">,
    "type" | "inputMode" | "autoComplete" | "placeholder" | "readOnly"
  > {
  fields: SavedFields;
  name: string;
  label: string;
  /** What explains the field. */
  noteId?: string;
}

/** A text field that is saved when it is left, or with Enter. */
export default function SavedField({
  fields,
  name,
  label,
  noteId,
  ...looks
}: SavedFieldProps) {
  return (
    <EditField
      label={label}
      origin={null}
      problem={fields.problems[name]}
      noteId={noteId}
    >
      {(control) => (
        <input
          autoComplete="off"
          {...looks}
          {...control}
          className="edit-input"
          autoCapitalize="off"
          spellCheck={false}
          enterKeyHint="done"
          data-field={name}
          value={fields.values[name] ?? ""}
          onChange={(event) => fields.change(name, event.target.value)}
          onBlur={({ relatedTarget }) =>
            fields.leave(
              name,
              relatedTarget instanceof HTMLElement
                ? relatedTarget.dataset.field
                : undefined,
            )
          }
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.nativeEvent.isComposing) {
              event.preventDefault();
              fields.leave(name);
            }
          }}
        />
      )}
    </EditField>
  );
}
