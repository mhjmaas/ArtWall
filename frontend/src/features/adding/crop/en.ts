import { english } from "@/lib/language/writing";

const { decimal, number } = english;

const left = (much: string) => `${much} of the picture is left.`;

export const en = {
  choice: {
    label: "What Artwall keeps",
    whole: "Whole picture",
    crop: "Crop to 16:9",
  },
  keys: "The crop. Arrow keys move it, plus and minus zoom, 0 starts over.",
  zoom: {
    label: "Zoom",
    out: "Zoom out",
    in: "Zoom in",
    times: (factor: number) => `${decimal(factor)} times`,
  },
  startOver: "Start over",
  /** How much of the picture is left. */
  left: {
    all: left("All"),
    nearlyAll: left("Nearly all"),
    nineTenths: left("Nine tenths"),
    fourFifths: left("Four fifths"),
    threeQuarters: left("Three quarters"),
    twoThirds: left("Two thirds"),
    threeFifths: left("Three fifths"),
    half: left("Half"),
    twoFifths: left("Two fifths"),
    third: left("Only a third"),
    quarter: left("Only a quarter"),
    fifth: left("Only a fifth"),
    tenth: left("Only a tenth"),
    little: left("Only a small part"),
  },
  /** What the user can do next. */
  hint: {
    move: "Drag the picture to move it.",
    upOrDown: "Drag the picture up or down, or zoom in.",
    leftOrRight: "Drag the picture left or right, or zoom in.",
    zoomIn: "Zoom in to crop it closer.",
  },
  soft: (width: number, height: number) =>
    `This crop has ${number(width)} × ${number(height)} pixels, and the Frame shows 3,840 × 2,160. It can look soft there.`,
  moves: "This picture moves. The crop is a still of its first image.",
};
