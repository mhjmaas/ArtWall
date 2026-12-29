import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "./messages";
import type { DetailsForm } from "./useDetailsForm";

interface EditNotesProps {
  form: DetailsForm;
  note: string | null;
}

/** What there is to know below the fields. */
export default function EditNotes({ form, note }: EditNotesProps) {
  const words = useMessages(messages);
  const { tryAgain } = useMessages(sharedMessages);
  return (
    <>
      {form.namesFailed && (
        <p className="edit-note">
          {words.noNames}{" "}
          <button type="button" className="text-link" onClick={form.retryNames}>
            {tryAgain}
          </button>
        </p>
      )}
      {note && <p className="edit-note">{note}</p>}
    </>
  );
}
