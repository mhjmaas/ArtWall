import { useId } from "react";
import EditField from "@/components/EditField";
import type { Source } from "@/features/lookup/sources/api";
import { useContact } from "@/features/lookup/sources/hooks/useContact";
import { inWords } from "./words";

/** Which sources receive the contact address, and what they get without it. */
function receivers(sources: Source[]): string {
  const names = sources
    .filter(({ receives_contact }) => receives_contact)
    .map(({ name }) => name);
  if (names.length === 0) {
    return "No source receives it now.";
  }
  const one = names.length === 1;
  return `${inWords(names)} ${one ? "receives it, so that it can" : "receive it, so that they can"} reach you about Artwall’s requests. Without it, ${one ? "it gets" : "they get"} Artwall’s project page.`;
}

/** The user's contact address, for the sources that ask who is asking. */
export default function ContactField({ sources }: { sources: Source[] }) {
  const contact = useContact();
  const noteId = useId();

  return (
    <form
      className="source-contact"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        contact.save();
      }}
    >
      <EditField
        label="Your contact address, if you like"
        origin={null}
        problem={contact.problem}
      >
        {(control) => (
          <input
            {...control}
            aria-describedby={[control["aria-describedby"], noteId]
              .filter(Boolean)
              .join(" ")}
            className="edit-input"
            type="email"
            autoComplete="email"
            placeholder="you@example.org"
            value={contact.address}
            onChange={(event) => contact.setAddress(event.target.value)}
            onBlur={contact.save}
          />
        )}
      </EditField>
      <p id={noteId} className="edit-note source-note source-contact-note">
        {receivers(sources)}
      </p>
      {/* Always there, so that a new text in it is announced. */}
      <p role="status" className="edit-note source-note">
        {contact.note}
      </p>
    </form>
  );
}
