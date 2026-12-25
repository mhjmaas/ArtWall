import type { DetailsForm } from "./useDetailsForm";

interface EditNotesProps {
  form: DetailsForm;
  note: string | null;
}

/** What there is to know below the fields. */
export default function EditNotes({ form, note }: EditNotesProps) {
  return (
    <>
      {form.namesError && (
        <p className="edit-note">
          Existing names cannot be suggested at the moment.{" "}
          <button type="button" className="text-link" onClick={form.retryNames}>
            Try again
          </button>
        </p>
      )}
      {note && <p className="edit-note">{note}</p>}
    </>
  );
}
