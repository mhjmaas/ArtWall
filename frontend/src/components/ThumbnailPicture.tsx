import type { ReactNode } from "react";
import type { Artwork } from "@/lib/api";
import FramedPicture from "./FramedPicture";
import { useThumbnail } from "@/hooks/useThumbnail";
import type { ThumbnailSize } from "@/lib/thumbnailSize";

/** An artwork's framed thumbnail, for a link that names the artwork. */
export default function ThumbnailPicture({
  artwork,
  size,
  soon = false,
  children,
}: {
  artwork: Artwork;
  size: ThumbnailSize;
  /** Load it already, before it is near the screen. */
  soon?: boolean;
  /** What hangs around the frame. */
  children?: ReactNode;
}) {
  const { placeRef, state, image } = useThumbnail(artwork, size, soon);
  return (
    <FramedPicture
      ref={placeRef}
      artwork={artwork}
      state={state}
      image={{ ...image, alt: "", draggable: false }}
      className="size-full"
    >
      {children}
    </FramedPicture>
  );
}
