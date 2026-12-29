import { useEffect } from "react";
import { messages, type EditWords } from "@/features/edit/messages";
import {
  isYesTo,
  typedArtist,
  yesTo,
  type SameArtistQuestion,
} from "@/features/edit/sameArtist";
import type { DetailsForm } from "@/features/edit/useDetailsForm";
import { useMessages } from "@/hooks/useMessages";
import { useSteadyField } from "@/hooks/useSteadyField";
import type { Language } from "@/lib/language/language";
import { nameKey } from "@/lib/searchText";
import { useSameArtistQuestion } from "./useSameArtistQuestion";

interface SameArtistLineProps {
  /** Ties the line to the field of the artist. */
  id: string;
  form: DetailsForm;
  /** The user is typing the name, so it can still be another one. */
  typing: boolean;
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
  const { saving, sameArtist: answer, answerSameArtist, review } = form;
  const typed =
    typing || review.problems.artist ? null : typedArtist(form, review.changes);
  const question = useSameArtistQuestion(
    typed,
    form.snapshot,
    form.problems.artist !== undefined,
  );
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
            {sentence(
              question,
              isYes,
              typed.name,
              form.language,
              words.sameArtist,
            )}
          </span>
          <button
            type="button"
            className="found-action"
            aria-disabled={saving}
            onKeyDown={(event) => {
              // A key that is held would say yes and take it back in turn.
              if (event.repeat) {
                event.preventDefault();
              }
            }}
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
