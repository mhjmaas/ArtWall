import ChangesNote from "@/components/ChangesNote";
import LeaveQuestion from "@/components/LeaveQuestion";
import DraftQuestion from "./DraftQuestion";
import type { EditForm } from "./useEditing";

interface EditLedgeProps {
  formId: string;
  form: EditForm;
  /** Back to the form, while the lookup has its place. */
  onBack: (() => void) | null;
}

/** The whole ledge while the form is open: the way out or back, and to save. */
export default function EditLedge({ formId, form, onBack }: EditLedgeProps) {
  const { saving, guard, error } = form;
  const count = form.review.changed.size;
  return (
    <>
      {onBack ? (
        <button type="button" className="button" onClick={onBack}>
          Back
        </button>
      ) : (
        <>
          <button
            type="button"
            className="button"
            aria-disabled={saving}
            onClick={guard.requestLeave}
          >
            Cancel
          </button>
          <p role="status" className="edit-count">
            <ChangesNote count={count}>No changes yet</ChangesNote>
          </p>
          <button
            type="submit"
            form={formId}
            className="button button-filled"
            disabled={count === 0}
            aria-busy={saving}
          >
            {saving ? "Saving…" : "Save details"}
          </button>
        </>
      )}
      {error && (
        <p role="alert" className="detail-notice label-card">
          {error}
        </p>
      )}
      {form.offer && <DraftQuestion {...form.offer} />}
      {guard.asking && <LeaveQuestion count={count} guard={guard} />}
    </>
  );
}
