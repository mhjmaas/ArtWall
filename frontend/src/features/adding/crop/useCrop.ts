import { useRef, useState } from "react";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import {
  canCrop,
  partsOf,
  savedSize,
  WIDEST,
  zoomedTo,
  type Crop,
  type CropChoice,
  type CropParts,
  type Size,
} from "./geometry";
import type { Glide } from "./pictureStyle";

interface ChosenCrop extends CropChoice {
  /** What it is a crop of. */
  file: PictureToAdd["file"];
  isPreview: boolean;
  glide: Glide;
}

export interface Cropping {
  isOn: boolean;
  /** A picture of fewer than 16 by 9 pixels can only be kept whole. */
  isPossible: boolean;
  size: Size;
  crop: Crop;
  glide: Glide;
  /** The pixels that the crop is saved with. */
  saved: Size;
  /** The choice to keep for later, which is known before the picture shows. */
  toKeep: CropChoice;
  /** What stays of the picture, or null when all of it does. */
  parts: CropParts | null;
  turn: (on: boolean) => void;
  /** Change the crop, going on from the latest one, also when it is not drawn yet. */
  change: (next: (crop: Crop) => Crop, glide: Glide) => void;
}

const NO_SIZE: Size = { width: 16, height: 9 };

/** Keep how a picture is cropped, for as long as it is being added. It starts with what
 * is kept of it from before, when the picture is the server's preview. */
export function useCrop(
  { file, shown, mayLieOnItsSide }: PictureToAdd,
  kept: CropChoice | null,
): Cropping {
  const isPreview = shown?.isPreview ?? false;
  const start: ChosenCrop = {
    file,
    isPreview,
    isOn: false,
    crop: WIDEST,
    glide: null,
  };
  const [stored, setStored] = useState<ChosenCrop>(
    kept ? { ...start, ...kept, isPreview: true } : start,
  );
  let chosen = stored;
  if (stored.file !== file) {
    chosen = start;
  } else if (shown && stored.isPreview !== isPreview) {
    // The browser showed it on its side until the preview came, so what was chosen is
    // another part now.
    chosen = { ...start, isOn: stored.isOn };
  }
  // Fingers move more often than the page is drawn.
  const latestRef = useRef(chosen);
  latestRef.current = chosen;
  const set = (changes: Partial<ChosenCrop>) => {
    latestRef.current = { ...latestRef.current, ...changes };
    setStored(latestRef.current);
  };
  const size = shown ?? NO_SIZE;
  const isPossible = shown !== null && canCrop(shown);
  const isOn = chosen.isOn && isPossible;
  // What is kept may be of another version, or of a crop that is out of its limits.
  const crop = shown
    ? zoomedTo(size, chosen.crop, chosen.crop.zoom)
    : chosen.crop;
  return {
    isOn,
    isPossible,
    size,
    crop,
    glide: chosen.glide,
    saved: savedSize(size, crop),
    parts: isOn ? partsOf(size, crop) : null,
    toKeep: {
      isOn: chosen.isOn,
      // On its side, it is another part of the preview that comes later.
      crop: mayLieOnItsSide && !chosen.isPreview ? WIDEST : chosen.crop,
    },
    turn: (on) => set({ isOn: on, glide: "mat" }),
    change: (next, glide) => set({ crop: next(latestRef.current.crop), glide }),
  };
}
