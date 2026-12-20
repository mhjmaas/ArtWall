import { useEffect, useRef, useState } from "react";
import type { Cover } from "@/lib/filterOptions";
import { thumbnailCache } from "@/lib/thumbnailCache";

// Three pixels for each one that a cover takes up, for sharp screens.
const WIDTH = 138;
const HEIGHT = 84;

// Drawn covers are a few kilobytes each, so every one is kept.
const drawnCovers = new Map<string, string>();

/** Fill a small picture with the middle of a large one. */
function drawCover(image: HTMLImageElement): string {
  const canvas = document.createElement("canvas");
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  const scale = Math.max(
    WIDTH / image.naturalWidth,
    HEIGHT / image.naturalHeight,
  );
  const width = image.naturalWidth * scale;
  const height = image.naturalHeight * scale;
  const context = canvas.getContext("2d");
  if (context) {
    context.imageSmoothingQuality = "high";
    context.drawImage(
      image,
      (WIDTH - width) / 2,
      (HEIGHT - height) / 2,
      width,
      height,
    );
  }
  return canvas.toDataURL("image/jpeg", 0.85);
}

/** The small picture beside an option. It stays a plain color without artwork. */
export default function CoverPicture({ cover }: { cover: Cover | null }) {
  const placeRef = useRef<HTMLSpanElement>(null);
  const [, setDrawn] = useState<string>();
  const sha256 = cover?.sha256;
  const thumbnailUrl = cover?.thumbnail_url;

  useEffect(() => {
    const place = placeRef.current;
    if (!place || !sha256 || !thumbnailUrl || drawnCovers.has(sha256)) {
      return;
    }
    const hold = thumbnailCache.holdForCover(
      { sha256, thumbnail_url: thumbnailUrl },
      place,
    );
    hold.entry.then(
      ({ image }) => {
        if (!drawnCovers.has(sha256)) {
          drawnCovers.set(sha256, drawCover(image));
        }
        hold.release();
        setDrawn(sha256);
      },
      // A picture that cannot be shown says so on the wall.
      () => hold.release(),
    );
    return hold.release;
  }, [sha256, thumbnailUrl]);

  const src = sha256 && drawnCovers.get(sha256);
  return (
    <span ref={placeRef} className="option-cover" data-empty={!cover || undefined}>
      {src && <img src={src} alt="" />}
    </span>
  );
}
