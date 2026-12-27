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
import PaintedLogo from "./PaintedLogo";
import SectionHeading from "./SectionHeading";
import type { Passing } from "@/features/wall/hooks/useWallGlide";
import { frameOf, motionsOf } from "@/features/wall/lib/hangMotion";
import { onDetour } from "@/features/wall/lib/glidePlan";
import type { WallScroll } from "@/features/wall/hooks/useWallScroll";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { framesShowing } from "@/lib/frameWords";
import type { Frame } from "@/lib/framesApi";
import { sizeInPlace } from "@/lib/thumbnailSize";
import { artworkAt, type FilterState, type WallState } from "@/lib/wallState";

// Room for a label with a title on two lines.
const LABEL_HEIGHT = 80;
const LABEL_GAP = 8;
// The tile of plaster.webp, as wall.css repeats it.
const PLASTER_WIDTH = 512;

interface HangingWallProps {
  batches: WallState["batches"];
  filters: FilterState;
  hang: Hang;
  scroll: WallScroll;
  /** What a glide along the wall shows, while there is one. */
  passing: Passing | null;
  /** How far glides have moved the art along the plaster that it hangs on. */
  plasterShift: number;
  frames: Frame[];
  /** Its art is about to move in from where other art hung. */
  arriving: boolean;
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
  passing: Passing | null,
) {
  const sections = new Set<number>();
  const ranges = [[firstGroup, lastGroup], ...(passing?.groups ?? [])];
  for (const [firstNear, lastNear] of ranges) {
    const first = hang.sectionOf(hang.firstPosition(firstNear)) - 1;
    const last = hang.sectionOf(hang.firstPosition(lastNear)) + 1;
    for (let section = Math.max(0, first); section <= last; section += 1) {
      sections.add(section);
    }
  }
  return [...sections].flatMap((section) => {
    const hung = hang.headingOf(section);
    const x =
      hung && passing?.detour ? onDetour(passing.detour, hung.x) : hung?.x;
    // One beyond the run would make it longer.
    const inRun =
      hung &&
      typeof x === "number" &&
      x >= origin &&
      x + hung.width <= origin + runWidth;
    if (!inRun) {
      return [];
    }
    const heading: HungHeading = x === hung.x ? hung : { ...hung, x };
    return [{ position: hang.sectionStart(section), heading }];
  });
}

export default function HangingWall({
  batches,
  filters,
  hang,
  scroll,
  passing,
  plasterShift,
  frames,
  arriving,
  onOpenDetail,
  onShow,
}: HangingWallProps) {
  const { scroller, origin, firstGroup, lastGroup } = scroll;
  const sharedWords = useMessages(sharedMessages);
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
  const soon = new Set<number>();
  for (const [first, last] of passing?.groups ?? []) {
    for (let group = first; group <= last; group += 1) {
      soon.add(group);
      groups.add(group);
    }
  }
  const detour = passing?.detour;
  const places = hungPlaces(
    hang,
    [...groups].sort((a, b) => a - b),
  ).flatMap((place) => {
    const x = detour ? onDetour(detour, place.x) : place.x;
    return x === null ? [] : [{ ...place, x }];
  });

  // In the order of the wall, with each heading before its artworks.
  const hung = [
    ...headingsNear(hang, scroll, passing),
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
    // The label would hang where a frame only passes.
    if (hang.labels || arriving || motionsOf(link).length > 0) {
      return;
    }
    const wall = scroller.getBoundingClientRect();
    const frame = frameOf(link);
    const top = frame.bottom - wall.top + LABEL_GAP;
    setLabel({
      position,
      hang,
      screenX:
        hang.placeOf(position).x -
        (link.getBoundingClientRect().left - wall.left),
      screenWidth: wall.width,
      indent: Math.max(0, frame.left - wall.left - LABEL_GAP),
      top: top + LABEL_HEIGHT <= scroll.height ? top : null,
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

  // It is at the very start, which a glide leaves or comes to as any other part.
  const logoX =
    hang.logo && (detour ? onDetour(detour, hang.logo.x) : hang.logo.x);
  const runStyle: CSSProperties & Record<"--wall-frame-width", string> = {
    width: scroll.runWidth,
    "--wall-frame-width": `${hang.frameWidth}px`,
  };
  // The plaster stays with the art when a long wall slides along behind the run.
  const plasterStyle = {
    backgroundPositionX: -((origin + plasterShift) % PLASTER_WIDTH),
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
      <div className="wall-run" style={runStyle}>
        <div
          className="wall-run-plaster"
          style={plasterStyle}
          aria-hidden="true"
        />
        <div className="wall-run-light" aria-hidden="true" />
        <div className="wall-run-art">
          {hang.logo && logoX !== null && logoX >= origin && (
            <PaintedLogo place={{ ...hang.logo, x: logoX }} origin={origin} />
          )}
          {hung.map((item) => {
            if ("heading" in item) {
              return (
                <SectionHeading
                  key={`section-${item.position}`}
                  heading={item.heading}
                  position={item.position}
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
                size={
                  artwork
                    ? sizeInPlace(artwork, place, hang.frameWidth)
                    : "small"
                }
                soon={soon.has(hang.groupOf(place.position))}
                onFrame={
                  artwork
                    ? framesShowing(frames, artwork.id, sharedWords)
                    : null
                }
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
    </div>
  );
}
