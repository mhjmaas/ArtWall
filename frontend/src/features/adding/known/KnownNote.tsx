import { useThumbnail } from "@/hooks/useThumbnail";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { followInPage } from "@/lib/navigation/routing";
import { UNKNOWN_ARTIST } from "@/lib/wallState";
import { folderLabel } from "@/features/adding/folders/folderTree";
import { hangs, knownWords, type KnownPicture } from "./known";

/** The way to the page of a work that hangs. */
export interface OpenWork {
  href: string;
  /** Leave for it, or ask first. */
  open: () => void;
}

function KnownWork({
  artwork,
  way,
}: {
  artwork: CompleteArtwork;
  way: OpenWork | null;
}) {
  const { placeRef, image } = useThumbnail(artwork, "small", true);
  const { title, artist, year, folder } = artwork;
  return (
    <div className="known-work">
      <div ref={placeRef} className="known-picture">
        {image.src && <img {...image} alt="" draggable={false} />}
      </div>
      <div>
        <b>{title}</b>
        <small>{[artist ?? UNKNOWN_ARTIST, year].filter(Boolean).join(", ")}</small>
        <small>{folderLabel(folder)}</small>
      </div>
      {way && (
        <a
          className="text-link"
          href={way.href}
          onClick={followInPage(way.open)}
        >
          Open it
        </a>
      )}
    </div>
  );
}

interface KnownNoteProps {
  /** Null while nothing is known, or for a new picture. */
  known: KnownPicture | null;
  isCropped: boolean;
  /** Null where another button leads to the work. */
  way: OpenWork | null;
}

/** Tells that the picture is there already, or that a missing work comes back with it.
 * It is always in the page, because a screen reader only reads out what comes into it. */
export default function KnownNote({ known, isCropped, way }: KnownNoteProps) {
  const words = known && knownWords(known, isCropped);
  return (
    <div role="status" className="known-status">
      {known && words && (
        <div className="known-note">
          <h2>{words.title}</h2>
          <p>{words.text}</p>
          {hangs(known) && <KnownWork artwork={known.artwork} way={way} />}
        </div>
      )}
    </div>
  );
}
