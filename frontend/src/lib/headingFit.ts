/** How large a heading is painted, and how much wall it needs. */

import { PHONE_WIDTH, type WallSize } from "./hangGroups";
import type { WallHeading } from "./wallSections";

export interface HeadingFit {
  width: number;
  /** Of all its words, at most. They are in the middle of the wall's height. */
  height: number;
  fontSize: number;
  /** Cut the title off after this many lines, so that it stays on the wall. */
  maxLines: number;
}

const TITLE_FONT = '600 100px "Ysabeau", "Gill Sans", "Optima", sans-serif';
const SMALL_FONT =
  '600 100px "Ysabeau Office", "Gill Sans", "Optima", sans-serif';
// As in .wall-lettering and .hung-heading, like the fonts and sizes here.
const TITLE_SPACING = -0.02;
const SMALL_SIZE = 18;
const SMALL_LINE = 1.35 * SMALL_SIZE;
const LINE_GAP = 10;
// The other name belongs to the title, so it is closer to it.
const OTHER_NAME_GAP = 2;
const MAX_DETAIL_LINES = 3;

const MAX_WIDTH = 520;
const MAX_SCREEN_SHARE = 0.7;
const MIN_TITLE_SIZE = 24;
const MAX_TITLE_LINES = 3;
// Room above and below the title, with the lines under it.
const SPACE_AROUND_TITLE = 160;

// Many small sections in a row should read as artwork and not as headings.
const SMALL_SECTION = 8;
const SMALL_SECTION_WIDTH = 300;
const SMALL_SECTION_DETAIL_WIDTH = 150;
const SMALL_SECTION_SCALE = 0.55;

// Titles have digits as high as capitals. A canvas measures the font's lower ones,
// which are at most this much narrower.
const LINING_DIGIT = 0.13;

let context: CanvasRenderingContext2D | null = null;
const measured = new Map<string, number>();

/** The width of a text for each pixel of its font size, once fonts are loaded. */
function relativeWidth(text: string, font: string): number {
  const key = `${font}\n${text}`;
  let width = measured.get(key);
  if (width === undefined) {
    context ??= document.createElement("canvas").getContext("2d");
    if (context) {
      context.font = font;
    }
    width = (context?.measureText(text).width ?? text.length * 60) / 100;
    measured.set(key, width);
  }
  return width;
}

/** The width of words in semibold, as on a filter token or under a title. */
export function smallTextWidth(text: string, fontSize: number): number {
  return relativeWidth(text, SMALL_FONT) * fontSize;
}

function titleWidth(text: string, fontSize: number): number {
  const digits = text.replace(/\D/g, "").length;
  const extra = text.length * TITLE_SPACING + digits * LINING_DIGIT;
  return (relativeWidth(text, TITLE_FONT) + extra) * fontSize;
}

/** Break a title between its words like a browser does. */
function wrapTitle(title: string, fontSize: number, maxWidth: number) {
  let line = "";
  let width = 0;
  let lines = 1;
  for (const word of title.split(/\s+/)) {
    const longer = line ? `${line} ${word}` : word;
    if (line && titleWidth(longer, fontSize) > maxWidth) {
      lines += 1;
      line = word;
    } else {
      line = longer;
    }
    width = Math.max(width, titleWidth(line, fontSize));
  }
  return { lines, width };
}

/**
 * Fit a heading on a wall. A long title wraps, and then shrinks. The browser may
 * still break a word that is wider than that, so text never leaves the heading.
 */
export function fitHeading(
  { title, otherName, detail, note }: WallHeading,
  count: number,
  wall: WallSize,
): HeadingFit {
  const largest =
    wall.width < PHONE_WIDTH
      ? 44
      : Math.max(44, Math.min(78, wall.height * 0.088));
  const small = count < SMALL_SECTION;
  const maxWidth = Math.min(
    small ? SMALL_SECTION_WIDTH : MAX_WIDTH,
    wall.width * MAX_SCREEN_SHARE,
  );
  const room = Math.max(MIN_TITLE_SIZE, wall.height - SPACE_AROUND_TITLE);

  let fontSize = Math.round(largest * (small ? SMALL_SECTION_SCALE : 1));
  let wrapped = wrapTitle(title, fontSize, maxWidth);
  while (
    fontSize > MIN_TITLE_SIZE &&
    (wrapped.width > maxWidth ||
      wrapped.lines > MAX_TITLE_LINES ||
      wrapped.lines * fontSize > room)
  ) {
    fontSize = Math.max(MIN_TITLE_SIZE, Math.floor(fontSize * 0.88));
    wrapped = wrapTitle(title, fontSize, maxWidth);
  }

  const detailWidth = smallTextWidth(detail, SMALL_SIZE);
  const otherWidth = otherName ? smallTextWidth(otherName.name, SMALL_SIZE) : 0;
  const width = Math.min(
    maxWidth,
    Math.max(
      wrapped.width,
      otherWidth,
      smallTextWidth(note, SMALL_SIZE),
      // The path of a small section wraps rather than take up wall.
      small ? Math.min(detailWidth, SMALL_SECTION_DETAIL_WIDTH) : detailWidth,
    ),
  );
  const maxLines = Math.floor(room / fontSize);
  // The browser breaks a word that is too wide, wherever it has to.
  const titleLines = wrapped.width > maxWidth ? maxLines : wrapped.lines;
  const detailLines = detailWidth > width ? MAX_DETAIL_LINES : 1;
  return {
    // A little spare room, because a browser rounds what it measures.
    width: Math.ceil(width * 1.01) + 2,
    height:
      titleLines * fontSize +
      (otherName ? OTHER_NAME_GAP + SMALL_LINE : 0) +
      (detail ? LINE_GAP + detailLines * SMALL_LINE : 0) +
      LINE_GAP +
      SMALL_LINE,
    fontSize,
    maxLines,
  };
}
