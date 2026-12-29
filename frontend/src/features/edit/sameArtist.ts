/** The question whether another name for the artist of a work is of the same artist. */

import type { DetailChanges } from "@/lib/completeArtwork";
import { isCount, isRecord } from "@/lib/guards";
import type { Language } from "@/lib/language/language";
import type { Fills } from "@/features/edit/found/foundValues";
import type { FormStart } from "./formStart";

/** A name that was typed for the artist of a work. */
export interface TypedArtist {
  /** The Artwork ID, also of a missing work. */
  work: string;
  name: string;
  /** That of the form. */
  language: Language;
}

/** What a form has to tell whether there is something to ask. */
interface ArtistInForm {
  start: FormStart;
  fills: Fills;
  language: Language;
}

/** The name to ask about, and to send a yes with: one that the user typed in place of
 * another. What a source or another work has tells itself who it is. */
export function typedArtist(
  { start, fills, language }: ArtistInForm,
  { artist: name }: DetailChanges,
): TypedArtist | null {
  return start.work !== null &&
    start.values.artist !== null &&
    name &&
    !fills.fields.artist
    ? { work: start.work, name, language }
    : null;
}

/** The name is one that nobody has, that of another artist, or one that this artist has
 * already, such as in another language. */
const KINDS = ["new-name", "two-artists", "own-name"] as const;

/** What a user says yes to. The server compares it with the art as it is then, because
 * two artists who became one cannot be taken apart again. */
export interface SameArtist {
  kind: (typeof KINDS)[number];
  /** The ID of the artist that the work has. */
  artist: number;
  /** That of the one who has the typed name, when the two are to become one. */
  other: number | null;
  /** What the artist of the work is called now. */
  artist_name: string;
  /** What the artist is called after a yes. That is not what was typed when the other
   * artist shows another name. */
  called: string;
}

export interface SameArtistQuestion extends SameArtist {
  /** The works on the wall by this artist, without the work itself. */
  other_works: number;
}

export function isSameArtist(value: unknown): value is SameArtist {
  return (
    isRecord(value) &&
    KINDS.some((kind) => kind === value.kind) &&
    isCount(value.artist) &&
    (value.other === null || isCount(value.other)) &&
    typeof value.artist_name === "string" &&
    typeof value.called === "string"
  );
}

export function isSameArtistQuestion(
  value: unknown,
): value is SameArtistQuestion {
  return isRecord(value) && isCount(value.other_works) && isSameArtist(value);
}

/** What a yes to a question says. */
export const yesTo = ({
  other_works,
  ...answer
}: SameArtistQuestion): SameArtist => answer;

/** Whether a yes was to this question. */
export const isYesTo = (
  question: SameArtist,
  answer: SameArtist | null,
): boolean =>
  answer !== null &&
  answer.kind === question.kind &&
  answer.artist === question.artist &&
  answer.other === question.other &&
  answer.artist_name === question.artist_name &&
  answer.called === question.called;
