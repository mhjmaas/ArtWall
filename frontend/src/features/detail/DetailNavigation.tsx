import type { Artwork } from "@/lib/api";
import { slideName } from "./detailSlide";
import { pictureRatio } from "@/components/FramedPicture";
import IconButton from "@/components/IconButton";
import { detailPath, isPlainLeftClick } from "@/lib/navigation/routing";
import ThumbnailPicture from "@/components/ThumbnailPicture";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";
import type { FilterState } from "@/lib/wallState";

export type Side = "previous" | "next";

const ARROWS = {
  previous: "M18 10H3M9 4l-6 6 6 6",
  next: "M2 10h15M11 4l6 6-6 6",
};

interface MoveButtonProps {
  side: Side;
  atEnd: boolean;
  /** It was pressed, and the wall has to load first. */
  waits: boolean;
  onMove: (side: Side) => void;
}

function MoveButton({ side, atEnd, waits, onMove }: MoveButtonProps) {
  const { beside } = useMessages(messages);
  return (
    <IconButton
      name={beside[side]}
      unavailable={atEnd}
      busy={waits}
      onPress={() => onMove(side)}
      size={20}
    >
      <path d={ARROWS[side]} />
    </IconButton>
  );
}

interface DetailNavigationProps {
  /** As in "12 of 745". */
  positionText: string;
  isFirst: boolean;
  isLast: boolean;
  /** The side that was asked for, while the wall has to load first. */
  waitingFor: Side | null;
  /** Null while the artwork has to stay, which leaves only its position. */
  onMove: ((side: Side) => void) | null;
}

/** The ledge's buttons to the artworks before and after the one on the wall. */
export function DetailNavigation({
  positionText,
  isFirst,
  isLast,
  waitingFor,
  onMove,
}: DetailNavigationProps) {
  const { beside } = useMessages(messages);
  if (!onMove) {
    return (
      <p className="detail-navigation detail-position m-0">{positionText}</p>
    );
  }
  return (
    <nav className="detail-navigation" aria-label={beside.name}>
      <MoveButton
        side="previous"
        atEnd={isFirst}
        waits={waitingFor === "previous"}
        onMove={onMove}
      />
      <span className="detail-position">{positionText}</span>
      <MoveButton
        side="next"
        atEnd={isLast}
        waits={waitingFor === "next"}
        onMove={onMove}
      />
      {/* Always there, so that a new text in it is announced. */}
      <span role="status" className="sr-only">
        {waitingFor && beside.waiting}
      </span>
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
  const { beside } = useMessages(messages);
  if (!artwork) {
    return null;
  }
  const nameOf = side === "previous" ? beside.previousIs : beside.nextIs;
  return (
    <a
      href={detailPath(artwork.id, filters)}
      className={`detail-neighbor detail-neighbor-${side}`}
      style={{
        ...pictureRatio(artwork),
        ...(repeated ? { viewTransitionName: "none" } : slideName(artwork)),
      }}
      aria-label={nameOf(artwork.title)}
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
