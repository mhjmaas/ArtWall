import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./language/messages";
import { addedWords, type AddedPicture } from "./savingApi";
import { useFilePicker, type StartAdding } from "./useFilePicker";

/**
 * Tells that a picture was just added, on a card of its own that is not about the work,
 * with the way to the next one.
 */
export default function AddedCard({
  added,
  start,
}: {
  added: AddedPicture;
  start: StartAdding;
}) {
  const words = useMessages(messages);
  const { title, notes } = addedWords(added, words);
  const picker = useFilePicker(start);
  const cardRef = useRef<HTMLElement>(null);
  // The words come after the card, so that they are announced.
  const [told, setTold] = useState(false);
  useEffect(() => setTold(true), []);
  useLayoutEffect(() => {
    if (told) {
      cardRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [told]);
  return (
    <section ref={cardRef} className="added-card label-card">
      <div role="status">
        {told && (
          <>
            <h2>{title}</h2>
            {notes.map((note) => (
              <p key={note}>{note}</p>
            ))}
          </>
        )}
      </div>
      <button type="button" className="button" onClick={picker.open}>
        {words.addAnother}
      </button>
      {picker.input}
    </section>
  );
}
