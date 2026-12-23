import type { EditForm } from "./useEditing";

/** What there is to know below the fields. */
export default function EditNotes({ form }: { form: EditForm }) {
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
      <p className="edit-note">
        Saved in Artwall only. Your picture file never changes.
      </p>
    </>
  );
}
