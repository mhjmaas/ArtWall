import { useId } from "react";
import SavedField from "@/features/lookup/SavedField";
import type { SavedFields } from "@/features/lookup/useSavedFields";
import { inWords } from "@/features/lookup/words";
import type { Source } from "./api";
import type { Contact } from "@/features/lookup/sources/hooks/useContact";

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
  const noteId = useId();
  const names = sources
    .filter(({ receives_contact }) => receives_contact)
    .map(({ name }) => name);

  return (
    <>
      <p id={noteId} className="source-about">
        Some sources want to know who is asking, so that they can reach you when
        something goes wrong. Without your address, they get the address of
        Artwall’s project page.
      </p>
      <div className="source-contact">
        <SavedField
          fields={fields}
          name="address"
          label="Email address, if you like"
          noteId={noteId}
          type="email"
          autoComplete="email"
          placeholder="you@example.org"
        />
      </div>
      {contact.loadError && (
        <p role="alert" className="edit-problem">
          The contact address could not be loaded. {contact.loadError}
        </p>
      )}
      <h3 className="source-heading">Who receives it</h3>
      <p className="source-receivers">
        {names.length > 0
          ? `${inWords(names)}.`
          : "No source receives it now."}
      </p>
    </>
  );
}
