import ChangesNote from "@/components/ChangesNote";
import LeaveQuestion from "@/components/LeaveQuestion";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import DraftQuestion from "@/features/edit/drafts/DraftQuestion";
import { messages } from "./messages";
import type { EditForm } from "./useEditing";

interface EditActionsProps {
  formId: string;
  form: EditForm;
  /** Back to the form, while the lookup has its place. */
  onBack: (() => void) | null;
}

/**
 * The way out of the form or back to it, and to save. They stand at the foot of the
 * form, or are the whole ledge in smaller windows.
 */
export default function EditActions({ formId, form, onBack }: EditActionsProps) {
  const words = useMessages(messages);
  const { forms } = useMessages(sharedMessages);
  const { saving, guard, error } = form;
  const count = form.review.changed.size;
  return (
    <>
      {onBack ? (
        <button type="button" className="button" onClick={onBack}>
          {words.back}
        </button>
      ) : (
        <>
          <button
            type="button"
            className="button"
            aria-disabled={saving}
            onClick={guard.requestLeave}
          >
            {forms.cancel}
          </button>
          <p role="status" className="edit-count">
            <ChangesNote count={count}>{words.noChanges}</ChangesNote>
          </p>
          <button
            type="submit"
            form={formId}
            className="button button-filled"
            disabled={count === 0}
            aria-busy={saving}
          >
            {saving ? forms.saving : words.save}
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
