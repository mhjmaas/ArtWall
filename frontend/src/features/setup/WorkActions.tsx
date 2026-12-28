import ChangesNote from "@/components/ChangesNote";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import type { UnsavedWork } from "./parts";

interface WorkActionsProps {
  work: UnsavedWork;
  onUp: () => void;
}

/** What finishes the work in a card, at its foot or on the ledge. On phones it has the
 * ledge for itself, with "Cancel" first as in the other forms. */
export default function WorkActions({ work, onUp }: WorkActionsProps) {
  const { forms } = useMessages(sharedMessages);
  const { changes, saving } = work;
  return (
    <>
      <p role="status" className="edit-count">
        {work.note ? (
          <span className="max-sm:sr-only">{work.note}</span>
        ) : (
          <ChangesNote count={changes}>{forms.noChanges}</ChangesNote>
        )}
      </p>
      <button
        type="button"
        className="button max-sm:order-first"
        disabled={saving}
        onClick={work.onCancel ?? onUp}
      >
        {forms.cancel}
      </button>
      <button
        type="submit"
        form={work.formId}
        className="button button-filled"
        aria-busy={saving}
      >
        {saving ? forms.saving : work.save}
      </button>
      {work.error && (
        <p role="alert" className="detail-notice label-card">
          {work.error}
        </p>
      )}
    </>
  );
}
