import type { Artwork } from "@/lib/api";
import { slideName } from "./detailSlide";
import { pictureRatio } from "@/components/FramedPicture";
import IconButton from "@/components/IconButton";
import { detailPath, isPlainLeftClick } from "@/lib/navigation/routing";
import ThumbnailPicture from "@/components/ThumbnailPicture";
import type { FilterState } from "@/lib/wallState";

export type Side = "previous" | "next";

const SIDES = {
  previous: { name: "Previous", arrow: "M18 10H3M9 4l-6 6 6 6" },
  next: { name: "Next", arrow: "M2 10h15M11 4l6 6-6 6" },
};

interface MoveButtonProps {
  side: Side;
  atEnd: boolean;
  onMove: (side: Side) => void;
}

function MoveButton({ side, atEnd, onMove }: MoveButtonProps) {
  const { name, arrow } = SIDES[side];
  return (
    <IconButton
      name={`${name} artwork`}
      unavailable={atEnd}
      onPress={() => onMove(side)}
      size={20}
    >
      <path d={arrow} />
    </IconButton>
  );
}

interface DetailNavigationProps {
  /** As in "12 of 745". */
  positionText: string;
  isFirst: boolean;
  isLast: boolean;
  /** Null while the artwork has to stay, which leaves only its position. */
  onMove: ((side: Side) => void) | null;
}

/** The ledge's buttons to the artworks before and after the one on the wall. */
export function DetailNavigation({
  positionText,
  isFirst,
  isLast,
  onMove,
}: DetailNavigationProps) {
  if (!onMove) {
    return (
      <p className="detail-navigation detail-position m-0">{positionText}</p>
    );
  }
  return (
    <nav className="detail-navigation" aria-label="Artworks beside this one">
      <MoveButton side="previous" atEnd={isFirst} onMove={onMove} />
      <span className="detail-position">{positionText}</span>
      <MoveButton side="next" atEnd={isLast} onMove={onMove} />
    </nav>
  );
}

interface NeighborProps {
  side: Side;
  artwork: Artwork | undefined;
  /** The same artwork hangs here twice, and only one of them can slide. */
  repeated: boolean;
  filters: FilterState;
  onMove: (side: Side) => void;
}

/** The artwork that hangs beside this one, partly in view on wide screens. */
export function Neighbor({
  side,
  artwork,
  repeated,
  filters,
  onMove,
}: NeighborProps) {
  if (!artwork) {
    return null;
  }
  return (
    <a
      href={detailPath(artwork.id, filters)}
      className={`detail-neighbor detail-neighbor-${side}`}
      style={{
        ...pictureRatio(artwork),
        ...(repeated ? { viewTransitionName: "none" } : slideName(artwork)),
      }}
      aria-label={`${SIDES[side].name}: ${artwork.title}`}
      draggable={false}
      onClick={(event) => {
        if (isPlainLeftClick(event)) {
          event.preventDefault();
          onMove(side);
        }
      }}
    >
      <span className="absolute inset-0">
        {/* The size that it needs once it hangs in the middle. */}
        <ThumbnailPicture key={artwork.id} artwork={artwork} size="large" />
      </span>
    </a>
  );
}
