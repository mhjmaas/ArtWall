/** Where a framed picture hangs and how it looks, to have it move on from there. */

interface Size {
  width: number;
  height: number;
}

export interface HungPicture {
  /** The middle of the frame in the window. */
  middle: { x: number; y: number };
  frame: Size;
  /** How wide the edge of the frame is. */
  edge: string;
  /** What the frame has around the picture and its mat. */
  opening: Size;
  /** The picture itself, inside its mat. */
  picture: Size;
  /** The color of the mat, or of the screen without one. */
  ground: string;
  /** What shades the edge of the picture. */
  shade: string;
}

function sizeOf({ width, height }: CSSStyleDeclaration): Size {
  return { width: Number.parseFloat(width), height: Number.parseFloat(height) };
}

/** Measure a frame of `FramedPicture`. Null when it has no picture in it. */
export function measureHung(frame: Element | null): HungPicture | null {
  const opening = frame?.querySelector(".picture-opening");
  if (!frame || !opening) {
    return null;
  }
  const { left, top, width, height } = frame.getBoundingClientRect();
  const around = getComputedStyle(opening);
  // It lies on the picture, also on a crop, which is larger than what shows of it.
  const cover = getComputedStyle(opening, "::after");
  return {
    middle: { x: left + width / 2, y: top + height / 2 },
    frame: { width, height },
    edge: getComputedStyle(frame).paddingTop,
    opening: sizeOf(around),
    picture: sizeOf(cover),
    ground: around.backgroundColor,
    shade: cover.boxShadow,
  };
}
