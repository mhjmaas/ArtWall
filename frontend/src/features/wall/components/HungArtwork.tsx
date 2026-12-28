import { memo, type FocusEvent, type PointerEvent } from "react";
import type { Artwork } from "@/lib/api";
import FramedPicture from "@/components/FramedPicture";
import HangingLabel from "./HangingLabel";
import type { Place } from "@/lib/hangGroups";
import { detailPath, isPlainLeftClick } from "@/lib/navigation/routing";
import ThumbnailPicture from "@/components/ThumbnailPicture";
import { useOpeningAhead } from "@/features/wall/hooks/useOpeningAhead";
import { messages } from "@/features/wall/messages";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import type { ThumbnailSize } from "@/lib/thumbnailSize";
import type { FilterState } from "@/lib/wallState";

const UNKNOWN_ARTWORK = {
  sha256: "",
  width: null,
  height: null,
  orientation: null,
};

interface HungArtworkProps extends Place {
  /** Missing while it loads; an empty frame then holds its place. */
  artwork: Artwork | undefined;
  position: number;
  /** The thumbnail that is sharp enough for its place. */
  size: ThumbnailSize;
  /** The screen is about to come here. */
  soon: boolean;
  /** Hang its label below it. */
  labelled: boolean;
  filters: FilterState;
  /** The Frames that show it, by name. Null when none does. */
  onFrame: string | null;
  onOpen: (artworkId: string, position: number) => void;
  /** Pointing at the artwork, or reaching it with the keyboard. */
  onPoint: (position: number, link: HTMLElement) => void;
  onLeave: () => void;
  onFocus: (position: number) => void;
}

/**
 * One place on the wall, as a link to its artwork's detail page. The same element
 * stays when the artwork arrives, so keyboard focus can wait for it there.
 */
export default memo(function HungArtwork({
  artwork,
  position,
  size,
  soon,
  labelled,
  filters,
  onFrame,
  x,
  y,
  width,
  height,
  onOpen,
  onPoint,
  onLeave,
  onFocus,
}: HungArtworkProps) {
  const { work, workLoading } = useMessages(messages);
  const langOf = useLangOf();
  const opening = useOpeningAhead(artwork);
  const link = artwork
    ? {
        href: detailPath(artwork.id, filters),
        "aria-label": work(artwork.title, artwork.artist, onFrame),
        // Most of the name is the title.
        lang: langOf(artwork.title_language),
        "data-artwork-id": artwork.id,
        "data-place": position,
      }
    : {
        role: "link",
        tabIndex: 0,
        "aria-disabled": true,
        "aria-label": workLoading,
        "data-empty-place": true,
      };

  return (
    <a
      {...link}
      className="absolute"
      style={{ left: x, top: y, width, height }}
      draggable={false}
      onClick={(event) => {
        if (artwork && isPlainLeftClick(event)) {
          event.preventDefault();
          onOpen(artwork.id, position);
        }
      }}
      onPointerEnter={(event: PointerEvent<HTMLAnchorElement>) => {
        opening.prepare(event.currentTarget);
        if (event.pointerType !== "touch") {
          onPoint(position, event.currentTarget);
        }
      }}
      onPointerLeave={() => {
        opening.forget();
        onLeave();
      }}
      onFocus={(event: FocusEvent<HTMLAnchorElement>) => {
        onFocus(position);
        opening.prepare(event.currentTarget);
        if (event.currentTarget.matches(":focus-visible")) {
          onPoint(position, event.currentTarget);
        }
      }}
      onBlur={() => {
        opening.forget();
        onLeave();
      }}
    >
      {artwork ? (
        <ThumbnailPicture key={artwork.id} artwork={artwork} size={size} soon={soon}>
          {labelled && (
            <div className="framed-picture-label">
              <HangingLabel artwork={artwork} />
            </div>
          )}
          {onFrame && <i className="frame-dot" aria-hidden="true" />}
        </ThumbnailPicture>
      ) : (
        <FramedPicture
          artwork={UNKNOWN_ARTWORK}
          state="loading"
          image={{ alt: "" }}
          className="size-full"
        />
      )}
    </a>
  );
});
