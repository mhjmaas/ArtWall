/** The groups of artwork that repeat along the wall, for its size. */

export interface WallSize {
  width: number;
  height: number;
}

/** A 16:9 box on the wall, in pixels from the wall's start and top. */
export interface Place {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** One line of a group: a large place, two small ones, or one small one. */
type Line = "large" | "pair" | "single";

export interface Group {
  places: Place[];
  width: number;
}

/** Walls narrower than this hang as on a phone. */
export const PHONE_WIDTH = 640;
/** Every artwork is this much narrower than the screen on either side. */
export const SCREEN_MARGIN = 24;
// A lower wall, as on a phone on its side, has room for two rows and no choice.
const LOW_WALL = 470;
const PHONE_LARGE_SHARE = 0.82;
const PHONE_LARGE_MAX = 420;

// The groups that repeat along the wall, by the number of rows they fill. A
// large place is as high as two rows.
const GROUPS = {
  2: [
    ["large"],
    ["pair", "pair"],
    ["single", "single"],
    ["large"],
    ["pair", "pair"],
  ],
  3: [
    ["large", "pair"],
    ["single", "single", "single"],
    ["pair", "large"],
    ["pair", "pair", "pair"],
    ["large", "pair"],
  ],
  4: [
    ["large", "pair", "pair"],
    ["single", "single", "single", "single"],
    ["pair", "large", "pair"],
    ["large", "large"],
    ["pair", "pair", "large"],
    ["single", "single", "single", "single"],
    ["pair", "large", "pair"],
  ],
  5: [
    ["large", "pair", "large"],
    ["pair", "large", "pair", "pair"],
    ["single", "single", "single", "single", "single"],
    ["pair", "pair", "large", "pair"],
    ["large", "pair", "pair", "pair"],
  ],
  6: [
    ["pair", "large", "pair", "pair", "pair"],
    ["pair", "pair", "pair", "pair", "pair", "pair"],
    ["large", "pair", "pair", "pair", "pair"],
    ["pair", "pair", "pair", "large", "pair"],
    ["single", "single", "single", "single", "single", "single"],
  ],
} satisfies Record<number, readonly Line[][]>;

/** How many rows of artwork hang above each other. Fewer is closer. */
export type Rows = keyof typeof GROUPS;
export const CLOSEST: Rows = 2;
export const FURTHEST: Rows = 6;

export function isRows(value: number): value is Rows {
  return value in GROUPS;
}

// On a phone as many of these as fit hang above each other.
const PHONE_LINES: readonly Line[][] = [
  ["large", "pair", "large", "pair", "pair", "pair", "pair"],
  ["pair", "large", "pair", "pair", "large", "pair", "pair"],
];

// Groups hang slightly higher or lower, as a share of the wall's height, so that
// their rows do not line up into a grid.
const GROUP_DRIFT = [0, 0.016, -0.014, 0.008, -0.006];

/**
 * The rows on a wall: the chosen number, or else what suits its height. Null on
 * phones, which have a single layout.
 */
export function wallRows(wall: WallSize, chosen: Rows | null): Rows | null {
  if (wall.width < PHONE_WIDTH || wall.height < LOW_WALL) {
    return null;
  }
  if (chosen) {
    return chosen;
  }
  if (wall.height < 660) {
    return 3;
  }
  return wall.height < 960 ? 4 : 5;
}

/** The rows on a wall that is lower for a while: never more than were chosen. */
export function loweredRows(wall: WallSize, chosen: Rows | null): Rows | null {
  const suited = wallRows(wall, null);
  return chosen && suited && chosen < suited ? chosen : suited;
}

export interface WallGroups {
  /** Space before the first thing on the wall and after the last. */
  margin: number;
  /** Space above the highest artwork. */
  top: number;
  groupGap: number;
  /** Space between a heading and its first artwork. */
  headingGap: number;
  /** Space between the last artwork of a section and the next heading. */
  sectionGap: number;
  frameWidth: number;
  /** Whether a label hangs below every artwork. */
  labels: boolean;
  /**
   * The groups in the order they repeat. Each is a list by how many artworks hang
   * in it, from one to a full group, so that a part of a group is centered too.
   */
  cycle: Group[][];
  /** How much lower a group hangs than the middle of the wall. */
  drift: (group: number) => number;
}

/** Work out the groups that fit a wall. */
export function createGroups(
  wall: WallSize,
  chosenRows: Rows | null,
): WallGroups {
  const phone = wall.width < PHONE_WIDTH;
  const distance = wallRows(wall, chosenRows);
  const labels = distance === CLOSEST;
  const rows = distance ?? 2;
  const short = wall.height < 500;
  const gap = phone ? 14 : labels ? 64 : rows >= 5 ? 24 : rows === 2 ? 30 : 34;
  // A label with a title on two lines fits between two rows.
  const rowGap = labels ? 96 : gap;
  const groupGap = phone ? gap : Math.round(gap * 1.2);
  const top = phone ? 20 : short ? 30 : 46;
  const bottom = phone ? 26 : labels ? 100 : short ? 36 : 56;
  const margin = phone ? 22 : 64;
  const available = Math.max(0, wall.height - top - bottom);

  // A large place spans a pair: two small places and the gap between them.
  const widest = wall.width - 2 * SCREEN_MARGIN;
  const rowHeight = (available - (rows - 1) * rowGap) / rows;
  const smallWidth = Math.round(
    phone
      ? (Math.min(wall.width * PHONE_LARGE_SHARE, PHONE_LARGE_MAX) - gap) / 2
      : Math.min(widest, Math.max(16, (rowHeight * 0.97 * 16) / 9)),
  );
  const largeWidth = 2 * smallWidth + gap;
  const frameWidth = Math.max(3, Math.min(9, (smallWidth * 9 * 0.034) / 16));
  const placeHeight = (width: number) =>
    Math.round(((width - 2 * frameWidth) * 9) / 16 + 2 * frameWidth);
  const lineHeight = (line: Line) =>
    placeHeight(line === "large" ? largeWidth : smallWidth);

  const fittingLines = (lines: readonly Line[]): Line[] => {
    let left = available;
    const fitting = lines.filter((line) => {
      const fits = lineHeight(line) <= left;
      left -= fits ? lineHeight(line) + rowGap : 0;
      return fits;
    });
    return fitting.length > 0 ? fitting : ["pair"];
  };

  const hangGroup = (lines: readonly Line[], count: number): Group => {
    const hung: { line: Line; places: number }[] = [];
    let left = count;
    for (const line of lines) {
      const places = Math.min(left, line === "pair" ? 2 : 1);
      if (places > 0) {
        hung.push({ line, places });
        left -= places;
      }
    }
    const groupHeight =
      hung.reduce((sum, { line }) => sum + lineHeight(line), 0) +
      (hung.length - 1) * rowGap;
    let y = Math.round(top + (available - groupHeight) / 2);
    const places: Place[] = [];
    for (const line of hung) {
      const width = line.line === "large" ? largeWidth : smallWidth;
      const height = lineHeight(line.line);
      for (let index = 0; index < line.places; index += 1) {
        places.push({ x: index * (smallWidth + gap), y, width, height });
      }
      y += height + rowGap;
    }
    return {
      places,
      width: Math.max(...places.map((place) => place.x + place.width)),
    };
  };

  // From close by on a tall screen, a large place would be wider than the screen.
  const groups: readonly Line[][] = phone
    ? PHONE_LINES.map(fittingLines)
    : GROUPS[rows].filter(
        (lines: Line[]) => largeWidth <= widest || !lines.includes("large"),
      );
  const cycle = groups.map((lines) => {
    const size = lines.reduce(
      (sum, line) => sum + (line === "pair" ? 2 : 1),
      0,
    );
    return Array.from({ length: size }, (_, index) =>
      hangGroup(lines, index + 1),
    );
  });
  return {
    margin,
    top,
    groupGap,
    headingGap: phone ? 22 : 40,
    sectionGap: groupGap + (phone ? 30 : 70),
    frameWidth,
    labels,
    cycle,
    drift: (group) =>
      phone || labels
        ? 0
        : Math.round(GROUP_DRIFT[group % GROUP_DRIFT.length] * wall.height),
  };
}
