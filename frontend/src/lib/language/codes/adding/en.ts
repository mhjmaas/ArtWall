import { folderName } from "@/lib/folderPaths";
import type { WordsOf } from "@/lib/language/codes/list";
import { english } from "@/lib/language/writing";

const { number } = english;

/** A folder of the art root, or the art root itself, whose path is empty. */
const called = (folder: string) =>
  folder ? `“${folderName(folder)}”` : "your art folder";

/** Why a picture to add is not taken, or not saved. */
export const adding: WordsOf<"adding"> = {
  "format-unknown": {
    title: "Artwall cannot read this file",
    advice: "Choose a JPEG, PNG, WebP, TIFF, GIF, or BMP.",
  },
  "format-not-read": ({ format }) => ({
    title: `Artwall cannot read ${format}`,
    advice: "Save the picture as JPEG first, and choose it again.",
  }),
  "picture-damaged": {
    title: "This picture cannot be read",
    advice: "The file may be damaged.",
  },
  "picture-too-large": ({ megabytes, most }) => ({
    title: `This file has ${number(megabytes)} MB`,
    advice: `Artwall takes up to ${number(most)} MB.`,
  }),
  "picture-over-limit": ({ most }) => ({
    title: `This file has more than ${number(most)} MB`,
    advice: `Artwall takes up to ${number(most)} MB.`,
  }),
  "too-many-pixels": ({ megapixels, most }) => ({
    title: `This picture has ${number(megapixels)} megapixels`,
    advice: `Artwall takes up to ${number(most)}.`,
  }),
  "disk-almost-full": ({ least }) => ({
    title: "Artwall’s own disk is almost full",
    advice:
      "Make room on the disk where Artwall keeps its catalog, and try again.",
    note: `Artwall takes no picture when less than ${number(least)} MB would stay free.`,
  }),
  "art-folder-empty": {
    title: "Your art folder is empty now",
    advice:
      "Artwall knows the art that hung here, and finds none of it. Check that the drive with your art is connected, and try again.",
    note: "Until then it adds nothing, so that your picture does not end up in the wrong place.",
    sentence:
      "Your art folder is empty now, so its drive may not be connected. Check that, and try again.",
  },
  "picture-gone": "This picture is not there any more.",
  "folder-refused":
    "Art in this folder would never hang on the wall. Choose another folder.",
  "folder-name-skipped":
    "Artwall skips folders with this name, so the picture would never hang. Choose another name.",
  "folder-name-unusable":
    "A folder cannot be called this. Use letters or numbers.",
  "folder-gone": ({ folder }) =>
    `${called(folder)} is not there now. Its drive may not be connected. Choose another folder, or try again.`,
  "folder-shut": ({ folder }) =>
    `Artwall cannot write in ${called(folder)}. Choose another folder, or allow it and try again.`,
  "folder-full": ({ folder }) =>
    `The disk with ${called(folder)} is full. Make room on it and try again, or choose a folder on another disk.`,
  "kind-missing": "Choose what this picture is. Nobody marked its folder yet.",
  "holds-missing": "Choose what this folder holds.",
  "known-otherwise":
    "What Artwall knows about this picture changed just now. Look at the details, and try again.",
  "own-disk-full":
    "Artwall’s own disk is almost full. Make room on the disk where Artwall keeps its catalog, and try again.",
  "crop-refused":
    "This part cannot be cut out of the picture. Go back and crop it again.",
};
