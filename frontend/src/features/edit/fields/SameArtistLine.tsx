import { useEffect } from "react";
import { messages, type EditWords } from "@/features/edit/messages";
import {
  isYesTo,
  yesTo,
  type SameArtistQuestion,
} from "@/features/edit/sameArtist";
import type { DetailsForm } from "@/features/edit/useDetailsForm";
import { useMessages } from "@/hooks/useMessages";
import { useSteadyField } from "@/hooks/useSteadyField";
import type { Language } from "@/lib/language/language";
import { nameKey, tidyName } from "@/lib/searchText";
import { useSameArtistQuestion, type TypedArtist } from "./useSameArtistQuestion";

interface SameArtistLineProps {
  /** Ties the line to the field of the artist. */
  id: string;
  form: DetailsForm;
  /** The user is typing the name, so it can still be another one. */
  typing: boolean;
}

/** The name to ask about: one that the user typed in place of another. What a source or
 * another work has tells itself who it is. */
function typedArtist({
  start,
  draft,
  fills,
  review,
  language,
}: DetailsForm): TypedArtist | null {
  const name = tidyName(draft.artist);
  return start.work !== null &&
    start.values.artist !== null &&
    name !== "" &&
    review.changed.has("artist") &&
    !review.problems.artist &&
    !fills.fields.artist
    ? { work: start.work, name, language }
    : null;
}

function sentence(
  { kind, artist_name, called, other_works }: SameArtistQuestion,
  isYes: boolean,
  typed: string,
  language: Language,
  words: EditWords["sameArtist"],
): string {
  if (!isYes) {
    return kind === "own-name"
      ? words.calledSo(artist_name, language)
      : words.ask(artist_name);
  }
  if (kind !== "two-artists") {
    return words.allGetIt(other_works + 1, language);
  }
  return nameKey(called) === nameKey(typed)
    ? words.becomeOne(other_works)
    : words.becomeOneCalled(other_works, called);
}

/**
 * Asks below the artist whether another name is of the same one. Leaving it alone changes
 * this work only, and nothing happens until the form is saved.
 */
export default function SameArtistLine({
  id,
  form,
  typing,
}: SameArtistLineProps) {
  const words = useMessages(messages);
  const { saving, sameArtist: answer, answerSameArtist, problems } = form;
  const typed = typing ? null : typedArtist(form);
  // The server refuses a yes when the art changed, also before this page knows of it.
  const art = `${form.snapshot} ${problems.artist ?? ""}`;
  const question = useSameArtistQuestion(typed, art);
  const isYes = !!question && isYesTo(question, answer);
  useEffect(() => {
    // There is another question by now, or none, so nobody said yes to it.
    if (typed && answer && question !== undefined && !isYes) {
      answerSameArtist(null);
    }
  }, [question]);
  useSteadyField(question);

  return (
    <div id={id} className="same-artist" role="status">
      {question && typed && (
        <div className="found-from">
          <span className="same-artist-words">
            {sentence(question, isYes, typed.name, form.language, words.sameArtist)}
          </span>
          <button
            type="button"
            className="found-action"
            aria-disabled={saving}
            onClick={({ detail: clicks }) => {
              // The second click of a double click would take it back.
              if (!saving && clicks <= 1) {
                answerSameArtist(isYes ? null : yesTo(question));
              }
            }}
          >
            {isYes
              ? words.undo
              : question.kind === "own-name"
                ? words.sameArtist.useName
                : words.sameArtist.yes}
          </button>
        </div>
      )}
    </div>
  );
}
