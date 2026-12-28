import { useEffect, useState } from "react";
import { requestSameArtist } from "@/features/edit/api";
import type {
  SameArtistQuestion,
  TypedArtist,
} from "@/features/edit/sameArtist";

interface Asked {
  about: string;
  question: SameArtistQuestion | null;
}

/**
 * Ask the server what there is to ask about a name. Undefined while it is not known, and
 * null when there is nothing to ask, or without an answer: the name can be saved for this
 * work anyway. It is asked again for another snapshot, and when the server refused a yes, because this
 * page may not know of the snapshot yet. Until the answer, the question stays.
 */
export function useSameArtistQuestion(
  typed: TypedArtist | null,
  snapshot: number | null,
  refused: boolean,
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
  }, [about, snapshot, refused]);

  if (!about) {
    return null;
  }
  return asked?.about === about ? asked.question : undefined;
}
