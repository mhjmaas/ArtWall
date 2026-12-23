import type { ReactNode } from "react";
import type { Artwork } from "@/lib/api";
import FramedPicture from "./FramedPicture";
import { useThumbnail } from "@/hooks/useThumbnail";

/** An artwork's framed thumbnail, for a link that names the artwork. */
export default function ThumbnailPicture({
  artwork,
  soon = false,
  children,
}: {
  artwork: Artwork;
  /** Load it already, before it is near the screen. */
  soon?: boolean;
  /** What hangs around the frame. */
  children?: ReactNode;
}) {
  const { placeRef, state, image } = useThumbnail(artwork, soon);
  return (
    <FramedPicture
      ref={placeRef}
      artwork={artwork}
      state={state}
      image={{
        ...image,
        alt: "",
        draggable: false,
        // Not an empty frame first, when the screen comes here from afar.
        decoding: soon ? "sync" : "async",
      }}
      className="size-full"
    >
      {children}
    </FramedPicture>
  );
}
