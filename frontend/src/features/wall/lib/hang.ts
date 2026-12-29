/** Where every artwork hangs, worked out from its position and the wall's size. */

import {
  createGroups,
  SCREEN_MARGIN,
  type Group,
  type Place,
  type Rows,
  type WallSize,
} from "@/lib/hangGroups";
import { fitHeading, type HeadingFit } from "@/lib/headingFit";
import { fitLogo } from "./hungLogo";
import type { WallAnchor } from "@/lib/navigation/wallAnchor";
import type { WallHeading, WallSection } from "@/lib/wallSections";

/** A section's heading, as it is painted on the wall. */
export interface HungHeading extends HeadingFit, WallHeading {
  x: number;
}

export interface Hang {
  width: number;
  count: number;
  frameWidth: number;
  /** Whether a label hangs below every artwork. */
  labels: boolean;
  /** Where the logo is painted, if the wall has room for it. */
  logo: Place | null;
  groupCount: number;
  groupOf: (position: number) => number;
  groupAtX: (x: number) => number;
  /** The position of the first artwork in a group. */
  firstPosition: (group: number) => number;
  places: (group: number) => Place[];
  placeOf: (position: number) => Place;
  sections: readonly WallSection[];
  sectionOf: (position: number) => number;
  /** The position of the first artwork in a section. */
  sectionStart: (section: number) => number;
  headingOf: (section: number) => HungHeading | null;
  /** Hold the first visible artwork. */
  anchorAt: (x: number) => WallAnchor;
  /** Hold the artwork on screen that is nearest to its middle. */
  middleAnchorAt: (x: number) => WallAnchor;
  anchorX: (anchor: WallAnchor) => number;
  /** Where the screen starts to show an artwork, or its section from the start. */
  stopX: (position: number) => number;
}

/** Where the map leads for an artwork, as far as the wall goes. */
export function stopOf(hang: Hang, position: number, screen: number): number {
  const x = hang.stopX(Math.min(position, hang.count - 1));
  return Math.min(Math.max(0, x), hang.width - screen);
}

/**
 * Where a drag along the map leads. Artworks of a group hang above each other, so the next
 * one can be further back. A drag goes evenly from one group to the next instead.
 */
export function passingX(hang: Hang, position: number, screen: number): number {
  const last = hang.count - 1;
  const group = hang.groupOf(Math.min(position, last));
  const first = hang.firstPosition(group);
  const next = hang.firstPosition(group + 1);
  const from = stopOf(hang, first, screen);
  const to = next > last ? hang.width - screen : stopOf(hang, next, screen);
  return from + ((to - from) * (position - first)) / Math.max(1, next - first);
}

/** The index of the last start that is not after the value. */
function lastStart(starts: readonly number[], value: number): number {
  let low = 0;
  let high = starts.length - 1;
  while (low < high) {
    const middle = Math.ceil((low + high) / 2);
    if (starts[middle] <= value) {
      low = middle;
    } else {
      high = middle - 1;
    }
  }
  return low;
}

/**
 * The nearest the screen can be to x with an artwork whole on it, and a margin
 * beside it. One that is too wide for that shows from its start.
 */
export function wholeX(
  x: number,
  left: number,
  width: number,
  screenWidth: number,
  margin: number,
): number {
  return Math.min(
    left - margin,
    Math.max(left + width + margin - screenWidth, x),
  );
}

/**
 * Hang the sections one after another. The groups of each start over and repeat,
 * so a place depends on the counts of the sections, and never on loaded artwork.
 */
export function createHang(
  sections: readonly WallSection[],
  wall: WallSize,
  chosenRows: Rows | null,
): Hang {
  const groups = createGroups(wall, chosenRows);
  const { margin, top, groupGap, headingGap, sectionGap, cycle, drift } = groups;

  const cycleStarts: number[] = [];
  const cycleXs: number[] = [];
  let cyclePositions = 0;
  let cycleWidth = 0;
  for (const bySize of cycle) {
    cycleStarts.push(cyclePositions);
    cycleXs.push(cycleWidth);
    cyclePositions += bySize.length;
    cycleWidth += bySize[bySize.length - 1].width + groupGap;
  }

  // Within a section, counted from its first group, artwork, and frame. This
  // counts whole cycles, so it is as fast for any number of artworks.
  const inCycle = (group: number) => group % cycle.length;
  const cyclesBefore = (group: number) => Math.floor(group / cycle.length);
  const groupInSection = (index: number) =>
    Math.floor(index / cyclePositions) * cycle.length +
    lastStart(cycleStarts, index % cyclePositions);
  const firstInSection = (group: number) =>
    cyclesBefore(group) * cyclePositions + cycleStarts[inCycle(group)];
  const xInSection = (group: number) =>
    cyclesBefore(group) * cycleWidth + cycleXs[inCycle(group)];
  const hungGroup = (group: number, artworksLeft: number): Group => {
    const bySize = cycle[inCycle(group)];
    return bySize[Math.min(bySize.length, artworksLeft) - 1];
  };

  // Where each section starts. A binary search in these finds the section.
  const headings: (HungHeading | null)[] = [];
  const positionStarts: number[] = [];
  const groupStarts: number[] = [];
  const xStarts: number[] = [];
  const artworkXs: number[] = [];
  let count = 0;
  let groupCount = 0;
  let end = 0;
  let logo: Place | null = null;
  for (const section of sections) {
    const x = count === 0 ? margin : end + sectionGap;
    const heading = section.heading && {
      ...section.heading,
      ...fitHeading(section.heading, section.count, wall),
      x,
    };
    if (count === 0) {
      logo = fitLogo(wall, x, top, heading);
    }
    // The first heading shares its column with the logo.
    const column = Math.max(
      heading?.width ?? 0,
      count === 0 && logo ? logo.width : 0,
    );
    const artworkX = x + (column ? column + headingGap : 0);
    const lastGroup = groupInSection(section.count - 1);
    headings.push(heading);
    positionStarts.push(count);
    groupStarts.push(groupCount);
    xStarts.push(x);
    artworkXs.push(artworkX);
    end =
      artworkX +
      xInSection(lastGroup) +
      hungGroup(lastGroup, section.count - firstInSection(lastGroup)).width;
    count += section.count;
    groupCount += lastGroup + 1;
  }

  const sectionOf = (position: number) => lastStart(positionStarts, position);
  const firstPosition = (group: number) => {
    if (group >= groupCount) {
      return count;
    }
    const section = lastStart(groupStarts, group);
    return (
      positionStarts[section] + firstInSection(group - groupStarts[section])
    );
  };
  const groupOf = (position: number) => {
    const section = sectionOf(position);
    return (
      groupStarts[section] + groupInSection(position - positionStarts[section])
    );
  };

  const groupAtX = (x: number) => {
    const section = lastStart(xStarts, x);
    const distance = Math.max(0, x - artworkXs[section]);
    const group =
      Math.floor(distance / cycleWidth) * cycle.length +
      lastStart(cycleXs, distance % cycleWidth);
    const nextSection = groupStarts[section + 1] ?? groupCount;
    return Math.min(groupStarts[section] + group, nextSection - 1);
  };

  const places = (group: number): Place[] => {
    const section = lastStart(groupStarts, group);
    const ownGroup = group - groupStarts[section];
    const left = sections[section].count - firstInSection(ownGroup);
    const x = artworkXs[section] + xInSection(ownGroup);
    return hungGroup(ownGroup, left).places.map((place) => ({
      ...place,
      x: x + place.x,
      y: place.y + drift(group),
    }));
  };

  const anchorAt = (x: number): WallAnchor => {
    // The first artwork that is at least half on screen is in this group or the
    // next one, unless the wall ends first.
    const group = groupAtX(x);
    for (const candidate of [group, group + 1]) {
      const hung = candidate < groupCount ? places(candidate) : [];
      const index = hung.findIndex((place) => place.x + place.width / 2 >= x);
      const place = hung[index];
      if (place) {
        return {
          position: firstPosition(candidate) + index,
          fraction: (x - place.x) / place.width,
          keptAt: null,
        };
      }
    }
    return { position: Math.max(0, count - 1), fraction: 0, keptAt: null };
  };

  const middleAnchorAt = (x: number): WallAnchor => {
    let nearest = anchorAt(x);
    let shortest = Infinity;
    for (let g = groupAtX(x); g <= groupAtX(x + wall.width); g += 1) {
      places(g).forEach((place, index) => {
        const middle = place.x + place.width / 2 - x;
        const distance = Math.hypot(
          middle - wall.width / 2,
          place.y + place.height / 2 - wall.height / 2,
        );
        const visible =
          place.x + place.width > x && place.x < x + wall.width;
        if (visible && distance < shortest) {
          shortest = distance;
          nearest = {
            position: firstPosition(g) + index,
            fraction: 0.5,
            keptAt: middle / wall.width,
          };
        }
      });
    }
    return nearest;
  };

  const placeOf = (position: number): Place => {
    const group = groupOf(position);
    return places(group)[position - firstPosition(group)];
  };

  const anchorX = ({ position, fraction, keptAt }: WallAnchor): number => {
    const { x: left, width } = placeOf(Math.min(position, count - 1));
    const x = left + fraction * width;
    if (keptAt === null) {
      return x;
    }
    // It may be larger now, and is shown whole.
    const keptX = x - keptAt * wall.width;
    return wholeX(keptX, left, width, wall.width, SCREEN_MARGIN);
  };

  const stopX = (position: number): number => {
    const section = sectionOf(position);
    return position === positionStarts[section]
      ? xStarts[section] - margin
      : placeOf(position).x - groupGap;
  };

  return {
    width: Math.max(wall.width, end + margin),
    count,
    frameWidth: groups.frameWidth,
    labels: groups.labels,
    logo,
    groupCount,
    groupOf,
    groupAtX,
    firstPosition,
    places,
    placeOf,
    sections,
    sectionOf,
    sectionStart: (section) => positionStarts[section],
    headingOf: (section) => headings[section] ?? null,
    anchorAt,
    middleAnchorAt,
    anchorX,
    stopX,
  };
}
