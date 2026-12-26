/** The arithmetic of a crop to 16:9: where it is, and how it moves and zooms. */

import { SCREEN_RATIO } from "@/lib/artworkShape";

export interface Size {
  width: number;
  height: number;
}

/** A crop that fills the Frame, whatever the size of the Frame and the picture. */
export interface Crop {
  /** 1 for the widest crop. */
  zoom: number;
  /** The middle of the crop, from 0 to 1 across the picture and down it. */
  x: number;
  y: number;
}

/** How a picture is kept, with the crop also while it is whole. */
export interface CropChoice {
  /** It is cropped, and not kept whole. */
  isOn: boolean;
  crop: Crop;
}

/** A place on the Frame, from 0 to 1 across its screen and down it. */
export interface Place {
  x: number;
  y: number;
}

/** What stays of a picture, as parts of it from 0 to 1 while it is upright. */
export interface CropParts {
  left: number;
  top: number;
  width: number;
  height: number;
}

export const WIDEST: Crop = { zoom: 1, x: 0.5, y: 0.5 };

const MAX_ZOOM = 4;
/** How far plus and minus zoom, on the Frame and on the slider. */
export const KEY_ZOOM = 1.1;
/** How far numbers that are worked out in another way can be off. */
const SLACK = 1e-6;

const between = (value: number, least: number, most: number) =>
  Math.min(Math.max(value, least), most);

function widestWidth({ width, height }: Size): number {
  return Math.min(width, height * SCREEN_RATIO);
}

/** How large the crop is, as parts of the picture. */
export function partSize(size: Size, zoom: number): Size {
  const width = widestWidth(size) / zoom;
  return { width: width / size.width, height: width / SCREEN_RATIO / size.height };
}

/** Whether there is a crop of at least 16 by 9 pixels. */
export function canCrop({ width, height }: Size): boolean {
  return width >= 16 && height >= 9;
}

/** Four times the widest crop, but never less than 16 by 9 pixels. */
export function maxZoom(size: Size): number {
  return between(widestWidth(size) / 16, 1, MAX_ZOOM);
}

/** Keep every edge of the picture out of view. */
function kept(size: Size, { zoom, x, y }: Crop): Crop {
  const part = partSize(size, zoom);
  return {
    zoom,
    x: between(x, part.width / 2, 1 - part.width / 2),
    y: between(y, part.height / 2, 1 - part.height / 2),
  };
}

/** What of the picture is at a place on the Frame. */
export function pointAt(size: Size, crop: Crop, place: Place): Place {
  const part = partSize(size, crop.zoom);
  return {
    x: crop.x + (place.x - 0.5) * part.width,
    y: crop.y + (place.y - 0.5) * part.height,
  };
}

/** Bring a point of the picture to a place on the Frame, at a zoom. */
export function broughtTo(
  size: Size,
  point: Place,
  place: Place,
  zoom: number,
): Crop {
  const next = between(zoom, 1, maxZoom(size));
  const part = partSize(size, next);
  return kept(size, {
    zoom: next,
    x: point.x - (place.x - 0.5) * part.width,
    y: point.y - (place.y - 0.5) * part.height,
  });
}

const MIDDLE: Place = { x: 0.5, y: 0.5 };

/** Zoom while what is at a place on the Frame stays there. */
export function zoomedTo(
  size: Size,
  crop: Crop,
  zoom: number,
  place = MIDDLE,
): Crop {
  return broughtTo(size, pointAt(size, crop, place), place, zoom);
}

/** Look further to a side, by a part of what the Frame shows. */
export function lookedAside(
  size: Size,
  crop: Crop,
  across: number,
  down: number,
): Crop {
  const part = partSize(size, crop.zoom);
  return kept(size, {
    zoom: crop.zoom,
    x: crop.x + across * part.width,
    y: crop.y + down * part.height,
  });
}

export const isWidest = (crop: Crop) => crop.zoom < 1.01;

export function isUntouched({ zoom, x, y }: Crop): boolean {
  const isOff = (value: number) => Math.abs(value) > 0.0005;
  return !isOff(zoom - 1) && !isOff(x - 0.5) && !isOff(y - 0.5);
}

export function partsOf(size: Size, crop: Crop): CropParts {
  const part = partSize(size, crop.zoom);
  return {
    left: Math.max(0, crop.x - part.width / 2),
    top: Math.max(0, crop.y - part.height / 2),
    ...part,
  };
}

/** The pixels that the crop is saved with. The server works them out in the same way, in
 * backend/src/artwall/adding/cropping.py. */
export function savedSize(size: Size, crop: Crop): Size {
  const width = widestWidth(size) / crop.zoom;
  const times = Math.floor(Math.min(width / 16, width / SCREEN_RATIO / 9) + SLACK);
  return { width: 16 * times, height: 9 * times };
}
