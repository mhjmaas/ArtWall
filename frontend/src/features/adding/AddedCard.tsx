import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { AddedWords } from "./savingApi";
import { useFilePicker, type StartAdding } from "./useFilePicker";

/**
 * Tells that a picture was just added, on a card of its own that is not about the work,
 * with the way to the next one.
 */
export default function AddedCard({
  words,
  start,
}: {
  words: AddedWords;
  start: StartAdding;
}) {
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
            <h2>{words.title}</h2>
            {words.note && <p>{words.note}</p>}
          </>
        )}
      </div>
      <button type="button" className="button" onClick={picker.open}>
        Add another picture
      </button>
      {picker.input}
    </section>
  );
}
