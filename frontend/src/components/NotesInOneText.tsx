import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import { inPlainWords, type Told } from "@/lib/told";

export interface NotesOfWork {
  /** The Curator's own words, and their language. */
  curators: string | null;
  language: string | null;
  /** What Artwall tells below them. */
  artwalls: Told[];
}

const saidByArtwall = ({ artwalls }: NotesOfWork, shared: SharedMessages) =>
  artwalls.map((told) => inPlainWords(told, shared)).join(" ");

/** The same as plain text, or null when there are no notes. */
export const textOfNotes = (
  notes: NotesOfWork,
  shared: SharedMessages,
): string | null =>
  [notes.curators, saidByArtwall(notes, shared)].filter(Boolean).join(" ") ||
  null;

export const hasNotes = ({ curators, artwalls }: NotesOfWork): boolean =>
  Boolean(curators) || artwalls.length > 0;

/** The Curator's notes on a work as one text, where there is no room for their two parts,
 * which can be in different languages. */
export default function NotesInOneText({ notes }: { notes: NotesOfWork }) {
  const { curators, language } = notes;
  const shared = useMessages(sharedMessages);
  const langOf = useLangOf();
  const said = saidByArtwall(notes, shared);
  return (
    <>
      {curators && (
        <i className="not-italic" lang={langOf(language)}>
          {curators}
        </i>
      )}
      {curators && said && " "}
      {said}
    </>
  );
}
