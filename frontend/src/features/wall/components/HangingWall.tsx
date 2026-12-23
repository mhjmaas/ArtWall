import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import type { Hang, HungHeading } from "@/features/wall/lib/hang";
import type { Place } from "@/lib/hangGroups";
import HangingLabel from "./HangingLabel";
import HungArtwork from "./HungArtwork";
import SectionHeading from "./SectionHeading";
import type { GroupRange } from "@/features/wall/hooks/useWallGlide";
import type { WallScroll } from "@/features/wall/hooks/useWallScroll";
import { framesShowing } from "@/lib/frameWords";
import type { Frame } from "@/lib/framesApi";
import { artworkAt, type FilterState, type WallState } from "@/lib/wallState";

// Room for a label with a title on two lines.
const LABEL_HEIGHT = 80;
const LABEL_GAP = 8;

interface HangingWallProps {
  batches: WallState["batches"];
  filters: FilterState;
  hang: Hang;
  scroll: WallScroll;
  /** The groups that the wall is about to come out at. */
  soon: GroupRange | null;
  frames: Frame[];
  onOpenDetail: (artworkId: string, position: number) => void;
  onShow: (start: number, end: number) => void;
}

interface HungPlace extends Place {
  position: number;
}

/** The label of an artwork, as it was placed on one particular hang. */
interface WallLabel {
  position: number;
  hang: Hang;
  /** The screen's left edge when it was placed, from the wall's start. */
  screenX: number;
  screenWidth: number;
  /** The frame's left edge on the screen. */
  indent: number;
  /** The label's top, or null to rest it on the wall's bottom edge. */
  top: number | null;
}

function hungPlaces(hang: Hang, groups: Iterable<number>): HungPlace[] {
  return [...groups].flatMap((group) =>
    hang.places(group).map((place, index) => ({
      ...place,
      position: hang.firstPosition(group) + index,
    })),
  );
}

/**
 * The headings near the screen, with one more on either side, so that a screen
 * reader always finds the next one.
 */
function headingsNear(
  hang: Hang,
  { firstGroup, lastGroup, origin, runWidth }: WallScroll,
) {
  const first = hang.sectionOf(hang.firstPosition(firstGroup)) - 1;
  const last = hang.sectionOf(hang.firstPosition(lastGroup)) + 1;
  const near: { position: number; heading: HungHeading }[] = [];
  for (let section = Math.max(0, first); section <= last; section += 1) {
    const heading = hang.headingOf(section);
    // One beyond the run would make it longer.
    const inRun =
      heading &&
      heading.x >= origin &&
      heading.x + heading.width <= origin + runWidth;
    if (inRun) {
      near.push({ position: hang.sectionStart(section), heading });
    }
  }
  return near;
}

export default function HangingWall({
  batches,
  filters,
  hang,
  scroll,
  soon,
  frames,
  onOpenDetail,
  onShow,
}: HangingWallProps) {
  const { scroller, origin, runWidth, firstGroup, lastGroup } = scroll;
  const [focused, setFocused] = useState<number | null>(null);
  const [label, setLabel] = useState<WallLabel | null>(null);

  const firstShown = hang.firstPosition(firstGroup);
  const endShown = hang.firstPosition(lastGroup + 1);
  useEffect(() => onShow(firstShown, endShown), [onShow, firstShown, endShown]);

  // A focused artwork and its neighbors stay on the wall wherever it moves, so
  // that Tab continues from there.
  const groups = new Set<number>();
  for (let group = firstGroup; group <= lastGroup; group += 1) {
    groups.add(group);
  }
  if (focused !== null) {
    const group = hang.groupOf(focused);
    for (const near of [group - 1, group, group + 1]) {
      if (near >= 0 && near < hang.groupCount) {
        groups.add(near);
      }
    }
  }
  const isSoon = (group: number) =>
    soon !== null && group >= soon[0] && group <= soon[1];
  for (let group = soon?.[0] ?? 0; isSoon(group); group += 1) {
    // One beyond the run would make it longer.
    const inRun = hang
      .places(group)
      .every(({ x, width }) => x >= origin && x + width <= origin + runWidth);
    if (inRun) {
      groups.add(group);
    }
  }
  const places = hungPlaces(
    hang,
    [...groups].sort((a, b) => a - b),
  );

  // In the order of the wall, with each heading before its artworks.
  const hung = [
    ...headingsNear(hang, scroll),
    ...places.map((place) => ({ position: place.position, place })),
  ].sort((a, b) => a.position - b.position);

  const labelled = label?.hang === hang && artworkAt(batches, label.position);

  const showLabel = (position: number, link: HTMLElement) => {
    if (!scroller) {
      return;
    }
    if (link === document.activeElement) {
      scroll.reveal(position);
    }
    if (hang.labels) {
      return;
    }
    const wall = scroller.getBoundingClientRect();
    const frame = (
      link.querySelector(".framed-picture") ?? link
    ).getBoundingClientRect();
    const top = frame.bottom - wall.top + LABEL_GAP;
    setLabel({
      position,
      hang,
      screenX:
        hang.placeOf(position).x -
        (link.getBoundingClientRect().left - wall.left),
      screenWidth: wall.width,
      indent: Math.max(0, frame.left - wall.left - LABEL_GAP),
      top: top + LABEL_HEIGHT <= wall.height ? top : null,
    });
  };

  // Every place is memoized, so it gets handlers that never change.
  const handlersRef = useRef({ onOpenDetail, showLabel });
  handlersRef.current = { onOpenDetail, showLabel };
  const open = useCallback(
    (artworkId: string, position: number) =>
      handlersRef.current.onOpenDetail(artworkId, position),
    [],
  );
  const point = useCallback(
    (position: number, link: HTMLElement) =>
      handlersRef.current.showLabel(position, link),
    [],
  );
  const hideLabel = useCallback(() => setLabel(null), []);

  const runStyle: CSSProperties & Record<"--wall-frame-width", string> = {
    width: scroll.runWidth,
    "--wall-frame-width": `${hang.frameWidth}px`,
  };
  return (
    <div
      ref={scroll.setScroller}
      className="wall-scroller"
      onScroll={scroll.onScroll}
      onBlur={({ currentTarget, relatedTarget }) => {
        // Clearing this between two artworks would take down the next one.
        if (relatedTarget && !currentTarget.contains(relatedTarget)) {
          setFocused(null);
        }
      }}
    >
      <div className="relative h-full" style={runStyle}>
        {hung.map((item) => {
          if ("heading" in item) {
            return (
              <SectionHeading
                key={`section-${item.position}`}
                heading={item.heading}
                origin={origin}
              />
            );
          }
          const { place } = item;
          const artwork = artworkAt(batches, place.position);
          return (
            <HungArtwork
              // By position, not ID: the element must outlive the loading of its
              // artwork and a rescan, so that keyboard focus stays on it.
              key={place.position}
              {...place}
              x={place.x - origin}
              artwork={artwork}
              soon={isSoon(hang.groupOf(place.position))}
              onFrame={artwork ? framesShowing(frames, artwork.id) : null}
              labelled={hang.labels}
              filters={filters}
              onOpen={open}
              onPoint={point}
              onLeave={hideLabel}
              onFocus={setFocused}
            />
          );
        })}
        {label && labelled && (
          <div
            className="hanging-label-line"
            style={{
              left: label.screenX + LABEL_GAP - origin,
              width: label.screenWidth - 2 * LABEL_GAP,
              gridTemplateColumns: `minmax(0, ${label.indent}px) max-content`,
              ...(label.top === null
                ? { bottom: LABEL_GAP }
                : { top: label.top }),
            }}
          >
            <HangingLabel artwork={labelled} />
          </div>
        )}
      </div>
    </div>
  );
}
