import { useMessages } from "@/hooks/useMessages";
import { hangs, knownWords, type KnownPicture } from "./known";
import KnownWork, { type DetailsOfWork, type OpenWork } from "./KnownWork";
import { messages } from "./messages";

interface KnownNoteProps {
  /** Null while nothing is known, or for a new picture. */
  known: KnownPicture | null;
  isCropped: boolean;
  /** Null where another button leads to the work. */
  way: OpenWork | null;
  /** Null while the picture is whole, because it is not added then. */
  details: DetailsOfWork | null;
}

/** Tells that the picture is there already, or that a missing work comes back with it.
 * It is always in the page, because a screen reader only reads out what comes into it. */
export default function KnownNote({
  known,
  isCropped,
  way,
  details,
}: KnownNoteProps) {
  const say = useMessages(messages);
  const words = known && knownWords(known, isCropped, say);
  return (
    <div role="status" className="known-status">
      {known && words && (
        <div className="known-note">
          <h2>{words.title}</h2>
          <p>{words.text}</p>
          {hangs(known) && (
            <KnownWork artwork={known.artwork} way={way} details={details} />
          )}
        </div>
      )}
    </div>
  );
}
