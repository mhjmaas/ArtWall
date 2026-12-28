import { useId } from "react";
import SavedField from "@/features/lookup/SavedField";
import type { SavedFields } from "@/features/lookup/useSavedFields";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import type { Source } from "./api";
import type { Contact } from "@/features/lookup/sources/hooks/useContact";
import { messages } from "./messages";

interface ContactLevelProps {
  contact: Contact;
  /** With the address. */
  fields: SavedFields;
  sources: Source[];
}

/** The user's contact address, for the sources that ask who is asking. */
export default function ContactLevel({
  contact,
  fields,
  sources,
}: ContactLevelProps) {
  const words = useMessages(messages).contact;
  const shared = useMessages(sharedMessages);
  const noteId = useId();
  const names = sources
    .filter(({ receives_contact }) => receives_contact)
    .map(({ name }) => name);

  return (
    <>
      <p id={noteId} className="source-about">
        {words.about}
      </p>
      <div className="source-contact">
        <SavedField
          fields={fields}
          name="address"
          label={words.address}
          noteId={noteId}
          type="email"
          autoComplete="email"
          placeholder={words.example}
        />
      </div>
      {contact.loadError && (
        <p role="alert" className="edit-problem">
          {words.notLoaded(reasonOf(contact.loadError, shared))}
        </p>
      )}
      <h3 className="source-heading">{words.receivers}</h3>
      <p className="source-receivers">{words.received(names)}</p>
    </>
  );
}
