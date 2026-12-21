import type { ReactNode } from "react";
import type { Artwork } from "@/lib/api";
import { useThumbnail } from "@/hooks/useThumbnail";

function ShownWork({ artwork }: { artwork: Artwork }) {
  const { placeRef, image } = useThumbnail(artwork);
  return (
    <span ref={placeRef} className="frame-screen-work">
      {image.src && <img {...image} alt="" draggable={false} />}
    </span>
  );
}

interface FrameScreenProps {
  /** The work that is on it, whole as the TV shows it. */
  artwork: Artwork | null;
  /** Mark it with the red dot, as the one that is on the Frame. */
  dot?: boolean;
  /** What to call it, where no text beside it does. */
  label?: string;
  className?: string;
  /** What is on the screen in the place of a work. */
  children?: ReactNode;
}

/** A small picture of a Frame on the wall, with what it shows now. */
export default function FrameScreen({
  artwork,
  dot = false,
  label,
  className = "",
  children,
}: FrameScreenProps) {
  return (
    <span
      className={`frame-screen ${className}`}
      role={label ? "img" : undefined}
      aria-label={label}
    >
      <span className="frame-screen-glass">
        {artwork ? (
          // Keyed, because a picture keeps the thumbnail that it started with.
          <ShownWork key={artwork.id} artwork={artwork} />
        ) : (
          children
        )}
      </span>
      {artwork && dot && <i className="frame-dot" aria-hidden="true" />}
    </span>
  );
}
