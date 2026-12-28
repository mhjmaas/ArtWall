import { useEffect, useState } from "react";
import { requestSameArtist } from "@/features/edit/api";
import type { SameArtistQuestion } from "@/features/edit/sameArtist";
import type { Language } from "@/lib/language/language";

/** A name that was typed for the artist of a work. */
export interface TypedArtist {
  /** The Artwork ID, also of a missing work. */
  work: string;
  name: string;
  /** That of the form. */
  language: Language;
}

interface Asked {
  about: string;
  question: SameArtistQuestion | null;
}

/**
 * Ask the server what there is to ask about a name. Undefined while it is not known, and
 * null when there is nothing to ask, or without an answer: the name can be saved for this
 * work anyway. It is asked again when `art` changes, and until then the question stays.
 */
export function useSameArtistQuestion(
  typed: TypedArtist | null,
  art: string,
): SameArtistQuestion | null | undefined {
  const [asked, setAsked] = useState<Asked | null>(null);
  const about = typed && JSON.stringify(typed);

  useEffect(() => {
    if (!typed || !about) {
      return;
    }
    const request = new AbortController();
    const answered = (question: SameArtistQuestion | null) => {
      if (!request.signal.aborted) {
        setAsked({ about, question });
      }
    };
    requestSameArtist(typed, request.signal).then(answered, () =>
      answered(null),
    );
    return () => request.abort();
  }, [about, art]);

  if (!about) {
    return null;
  }
  return asked?.about === about ? asked.question : undefined;
}
