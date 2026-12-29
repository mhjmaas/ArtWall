import type { ReactNode } from "react";
import { called } from "@/lib/language/labels/en";
import { english, type Writing } from "@/lib/language/writing";

const { ago, all, number, titled } = english;

const picture = "Your picture";
const notArrived = "The picture did not arrive";
const failed = "Something went wrong in Artwall. Its log may tell more.";
const noAnswer =
  "Artwall does not answer. Check that it is running and that this device is on your network.";

type LeftOut = "date" | "place" | "both";

const leftOut: Record<LeftOut, string> = {
  date: "The date of the photo is left out.",
  place: "The place of the photo is left out.",
  both: "The date and place of the photo are left out.",
};

const allow =
  "Give the user that runs Artwall permission to write in the folder.";

/** What the pages for adding a picture say, but for its crop, its folder, and what
 * Artwall knows of it, which have words of their own. */
export const en = {
  picture,
  details: "Details",
  step: (step: 1 | 2) => `Step ${step} of 2`,
  wayOut: {
    toWall: "Back to wall",
    wall: "Wall",
    toFirstSetup: "Back to the setup",
  },
  back: "Back",
  next: "Next",
  add: "Add picture",
  addAnother: "Add another picture",
  chooseAnother: "Choose another",
  openWork: "Open the work",
  keepEditing: "Keep editing",
  /** The same on the narrowest screens. */
  edit: "Edit",
  /** On the ledge, beside why. */
  notAdded: "Not added yet.",
  noAnswerYet: "No answer yet.",
  noAnswer,
  choosing: {
    action: "Choose a picture",
    text: "Choose the picture that you want to add.",
  },
  arriving: {
    sending: "Sending your picture",
    /** With how much of it is sent, which a screen reader does not have to hear for
     * every percent. */
    sent: (percent: number, seen: (words: string) => ReactNode) => (
      <>Sending your picture{seen(`, ${percent}%`)}</>
    ),
    tryingAgain: "Artwall does not answer. Trying again…",
    /** The same for a phone. */
    tryingAgainShort: "No answer. Trying again…",
    makingPreview: "Making a preview…",
    needsPreview:
      "This browser cannot show this file, so Artwall makes a preview of it first.",
    tiffNeedsPreview:
      "This browser cannot show a TIFF, so Artwall makes a preview of it first.",
    gettingReady: "Getting your picture ready…",
  },
  /** How a whole picture looks on the Frame. */
  whole: {
    withMat: "Nothing is cut off. On the Frame it starts with a mat around it.",
    fits: "It fits the Frame, so it needs no mat.",
    onBlack:
      "Nothing is cut off. Your Frame offers no mats, so the rest of its screen stays black.",
    soft: (width: number, height: number) =>
      `It has ${number(width)} × ${number(height)} pixels, and the Frame shows 3,840 × 2,160. It can look soft there.`,
  },
  /** What the file is called in its folder, and what is saved of it. */
  savedAs: {
    title: "Saved as",
    whole: (width: number, height: number) =>
      `Your own file, unchanged, with ${number(width)} × ${number(height)} pixels.`,
    /** With what is left out of the photo. */
    crop: (width: number, height: number, without: LeftOut | null) =>
      [
        `A new JPEG of ${number(width)} × ${number(height)} pixels.`,
        without && leftOut[without],
      ]
        .filter(Boolean)
        .join(" "),
    numbered:
      "Another picture in this folder has this name, so this one gets a number.",
  },
  /** What there is to say about the kind. */
  kind: {
    unmarked: "Nobody marked this folder yet, so say what this picture is.",
    ownOnly: "This is for this picture alone. The folder stays without a mark.",
    leftAlone: "It is not art, so the Curator leaves it alone.",
    /** What it is because of an earlier folder, and whether there is a Curator that
     * leaves it alone. */
    earlier: (kind: "ai-image" | "other", hasCurator: boolean) =>
      [
        kind === "ai-image"
          ? "An AI image, because of the folder it was in before."
          : "Not art, because of the folder it was in before.",
        hasCurator && "The Curator leaves it alone.",
      ]
        .filter(Boolean)
        .join(" "),
  },
  problem: {
    failed,
    notArrived: titled({ title: notArrived, advice: failed }),
    notArrivedWithoutAnswer: titled({
      title: notArrived,
      advice: noAnswer,
      sentence:
        "The picture did not arrive, because Artwall does not answer. Check that it is running and that this device is on your network.",
    }),
    heldBack: (megabytes: number) => {
      const advice = `Something between this browser and Artwall, such as a proxy, does not let a file of ${number(megabytes)} MB through. Allow larger files there, or choose a smaller one.`;
      return titled({ title: notArrived, advice, sentence: advice });
    },
    sentAway: titled({
      title: "Artwall does not have this picture any more",
      advice: "Choose it again. What you filled in is still here.",
    }),
    maybeSaved:
      "The connection dropped before Artwall could answer, so the picture may be on your wall already. Try again: it is never added twice.",
    turnedSince:
      "This picture was on its side while you cropped it. Go back and crop it again.",
  },
  leaving: {
    title: "Leave without adding it?",
    crop: "Your crop is not kept.",
    details: "What you filled in is not kept.",
    onItsWay: "It has not arrived yet.",
    stay: "Stay",
    leave: "Leave",
  },
  /** Whether to go on with a picture from before. */
  goingOn: {
    title: "Go on with it?",
    /** How long ago, or null for less than a minute. */
    chosen: (passed: Parameters<Writing["ago"]> | null) =>
      passed ? `You chose it ${ago(...passed)}.` : "You chose it just now.",
    goOn: "Go on",
    drop: "Drop it",
  },
  readOnly: {
    title: "Artwall can only read your art folder",
    text: "It cannot add pictures until it may write there as well.",
    inHomeAssistant: (setting: (words: string) => ReactNode) => (
      <>
        {allow} In Home Assistant, switch {setting("Read-only")} off for the storage with
        your art, and start Artwall again.
      </>
    ),
    inDocker: `${allow} In Docker, also take “read_only” or “readonly” away from the art folder, and start Artwall again.`,
  },
  dropping: {
    title: "Drop it to add it to your wall",
    text: "One picture at a time: JPEG, PNG, WebP, TIFF, GIF, or BMP.",
    several: "Artwall adds one picture at a time. Drop just one.",
  },
  /** On the page of the work that the picture became. An empty folder is the art
   * folder itself. */
  added: {
    already: "It was added already",
    beforeLostAnswer: "Just before the connection dropped.",
    returned: (folder: string) =>
      `It is back, in ${called(folder)}`,
    to: (folder: string) =>
      `Added to ${called(folder)}`,
    waits: "The Curator looks at it soon.",
    /** After a source told that artists with these names are the same person. */
    oneArtist: (names: string[]) => `${all(names)} are one artist now.`,
  },
};
