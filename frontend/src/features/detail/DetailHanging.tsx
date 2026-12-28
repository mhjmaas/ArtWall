import { useLangOf } from "@/hooks/useLangOf";
import { useState, type ComponentProps } from "react";
import type { Artwork } from "@/lib/api";
import { Neighbor, type Side } from "./DetailNavigation";
import { slideName } from "./detailSlide";
import { isZooming } from "./detailZoom";
import FramedPicture, {
  pictureRatio,
  type ScreenView,
} from "@/components/FramedPicture";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";
import type { Original } from "./useOriginal";
import { useThumbnail } from "@/hooks/useThumbnail";
import type { FilterState } from "@/lib/wallState";

/** The gallery's sticker, by the artwork that is on a Frame now. */
function OnFrameDot({ frames }: { frames: string }) {
  const words = useMessages(messages).onFrames(frames);
  return (
    <i className="frame-dot" role="img" aria-label={words} title={words} />
  );
}

/** The original in its frame, with the thumbnail there until it arrives. */
function HungOriginal({
  artwork,
  ...picture
}: { artwork: Artwork } & Pick<
  ComponentProps<typeof FramedPicture>,
  "state" | "image" | "className" | "screen" | "children"
>) {
  // A small one from the wall stands in for it until it is there. It does not wait
  // until the page has been drawn and is found to be on the screen.
  const thumbnail = useThumbnail(artwork, "large", true);
  return (
    <FramedPicture
      {...picture}
      ref={thumbnail.placeRef}
      artwork={artwork}
      preview={thumbnail.state === "unavailable" ? undefined : thumbnail.image}
    />
  );
}

interface DetailHangingProps {
  artwork: Artwork;
  original: Original;
  /** The artwork came after another one, so its frame is simply there. */
  moved: boolean;
  /** How the Frame would show it, while that is what the page is about. */
  screen: ScreenView | undefined;
  /** The Frames that show it, by name. Null when none does. */
  onFrame: string | null;
  neighbors: Partial<Record<Side, Artwork>>;
  filters: FilterState;
  onMove: (side: Side) => void;
}

/** The artwork in its frame, between the ones before and after it. */
export default function DetailHanging({
  artwork,
  original,
  moved,
  screen,
  onFrame,
  neighbors,
  filters,
  onMove,
}: DetailHangingProps) {
  // Coming from the wall, the zoom already brings the frame closer.
  const langOf = useLangOf();
  const [zoomed] = useState(isZooming);
  const approaching = !moved && !zoomed;
  const ownShape = !screen && original.state !== "unavailable";
  return (
    <div
      className="detail-hanging"
      style={{
        ...pictureRatio(ownShape ? artwork : null),
        ...slideName(artwork),
      }}
    >
      <Neighbor
        side="previous"
        artwork={neighbors.previous}
        repeated={neighbors.previous?.id === artwork.id}
        filters={filters}
        onMove={onMove}
      />
      <HungOriginal
        key={artwork.id}
        artwork={artwork}
        state={original.state}
        image={{
          ...original.image,
          alt: artwork.title,
          lang: langOf(artwork.title_language),
        }}
        screen={screen}
        className={`detail-picture ${approaching ? "detail-picture-opening" : ""}`}
      >
        {onFrame && <OnFrameDot frames={onFrame} />}
      </HungOriginal>
      <Neighbor
        side="next"
        artwork={neighbors.next}
        repeated={
          neighbors.next?.id === artwork.id ||
          neighbors.next?.id === neighbors.previous?.id
        }
        filters={filters}
        onMove={onMove}
      />
    </div>
  );
}
