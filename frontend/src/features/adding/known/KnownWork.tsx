import { useId } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { useThumbnail } from "@/hooks/useThumbnail";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { sharedMessages } from "@/lib/language/messages";
import { followInPage } from "@/lib/navigation/routing";
import { folderLabel } from "@/features/adding/folders/folderTree";
import { messages as folderMessages } from "@/features/adding/folders/messages";
import { messages } from "./messages";

/** The way to the page of a work that hangs. */
export interface OpenWork {
  href: string;
  /** Leave for it, or ask first. */
  open: () => void;
}

/** Taking over the details of a work, or taking them out of the form again. */
export interface DetailsOfWork {
  /** They are in the form. */
  isUsed: boolean;
  use: () => void;
  undo: () => void;
  /** What is in the form cannot change now. */
  saving: boolean;
}

interface KnownWorkProps {
  artwork: CompleteArtwork;
  way: OpenWork | null;
  /** Null where they cannot be taken over. */
  details: DetailsOfWork | null;
}

/** A work that hangs already, with what can be done with it. */
export default function KnownWork({ artwork, way, details }: KnownWorkProps) {
  const { labels } = useMessages(sharedMessages);
  const words = useMessages(messages);
  const folderWords = useMessages(folderMessages);
  const langOf = useLangOf();
  const titleId = useId();
  const { placeRef, image } = useThumbnail(artwork, "small", true);
  const { title, artist, year, folder } = artwork;
  return (
    <div className="known-work" role="group" aria-labelledby={titleId}>
      <div ref={placeRef} className="known-picture">
        {image.src && <img {...image} alt="" draggable={false} />}
      </div>
      <div>
        <b id={titleId} lang={langOf(artwork.title_language)}>
          {title}
        </b>
        <small>{[artist ?? labels.none.artist, year].filter(Boolean).join(", ")}</small>
        <small>{folderLabel(folder, folderWords)}</small>
      </div>
      {(way || details) && (
        <div className="known-ways">
          {details && (
            <button
              type="button"
              className="text-link"
              aria-disabled={details.saving}
              // One button, so that it keeps the focus. The second press of a double
              // click would undo the first.
              onClick={({ detail: presses }) => {
                if (!details.saving && presses < 2) {
                  (details.isUsed ? details.undo : details.use)();
                }
              }}
            >
              {details.isUsed ? words.undo : words.useDetails}
            </button>
          )}
          {way && (
            <a
              className="text-link"
              href={way.href}
              onClick={followInPage(way.open)}
            >
              {words.open}
            </a>
          )}
        </div>
      )}
    </div>
  );
}
