import type { CSSProperties } from "react";
import type { ScreenView } from "@/components/FramedPicture";
import { SCREEN_RATIO } from "@/lib/artworkShape";
import type { Crop, Size } from "./geometry";

/** How long the picture takes to its next place, as one of the motion tokens. Null: it
 * is there at once. */
export type Glide = "mat" | "lift" | "ink" | "quick" | null;

/** The size of a picture that just fills the Frame, in percent of its screen. */
function filling(size: Size): Size {
  const ratio = size.width / size.height / SCREEN_RATIO;
  return { width: 100 * Math.max(1, ratio), height: 100 * Math.max(1, 1 / ratio) };
}

/**
 * Place a picture on a screen of 16:9, by its top left corner and its scale. The scale
 * and the place glide in step, so no edge comes into view between two crops.
 */
function placed(
  full: Size,
  left: number,
  top: number,
  scale: number,
  glide: Glide,
): CSSProperties {
  const [x, y] = [(left / full.width) * 100, (top / full.height) * 100];
  return {
    inset: "0 auto auto 0",
    width: `${full.width}%`,
    maxWidth: "none",
    height: `${full.height}%`,
    margin: 0,
    objectFit: "fill",
    transform: `translate(${x}%, ${y}%) scale(${scale})`,
    transformOrigin: "0 0",
    transitionProperty: "transform, opacity",
    transitionDuration: `${glide ? `var(--duration-${glide})` : "0s"}, var(--duration-part)`,
    transitionTimingFunction: "var(--ease-settle), ease-out",
  };
}

/** Place a picture so that its crop fills the screen. */
export function croppedStyle(
  size: Size,
  crop: Crop,
  glide: Glide = null,
): CSSProperties {
  const full = filling(size);
  return placed(
    full,
    50 - crop.x * full.width * crop.zoom,
    50 - crop.y * full.height * crop.zoom,
    crop.zoom,
    glide,
  );
}

/** Place a whole picture in the middle of its mat. */
export function wholeStyle(
  size: Size,
  { matWidth }: ScreenView,
  glide: Glide = null,
): CSSProperties {
  const full = filling(size);
  const scale = (100 - 2 * matWidth) / Math.max(full.width, full.height);
  return placed(
    full,
    (100 - full.width * scale) / 2,
    (100 - full.height * scale) / 2,
    scale,
    glide,
  );
}
