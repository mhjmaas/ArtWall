import type { ReactNode } from "react";
import type { Artwork } from "./api";
import FramedPicture from "./FramedPicture";
import { useThumbnail } from "./useThumbnail";

/** An artwork's framed thumbnail, for a link that names the artwork. */
export default function ThumbnailPicture({
  artwork,
  children,
}: {
  artwork: Artwork;
  /** What hangs around the frame. */
  children?: ReactNode;
}) {
  const { placeRef, state, image } = useThumbnail(artwork);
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
