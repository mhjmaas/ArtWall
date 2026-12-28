/** What each step of the first-time setup asks, beside its panel. */

import type { FirstSetupWords } from "./messages";
import type { AskingStep } from "./stepOrder";
import type { ArtFound } from "./useArtFound";

export interface StepWords {
  question: string;
  text: string;
  /** What happens, one thing to a line, where there is room beside the panel. */
  points?: string[];
  /** More to know, left out on phones. */
  more?: string;
  /** What to know on every screen. */
  note?: string;
}

/** What the steps depend on. */
interface Known {
  /** Artwall started in the language of Home Assistant, and still is in it. */
  followsHomeAssistant: boolean;
  /** A Frame is connected. */
  hasFrame: boolean;
  /** The Curator has a model. */
  hasModel: boolean;
  found: ArtFound;
  /** The pictures that the catalog holds. */
  pictures: number | null;
}

export function stepWords(
  step: AskingStep,
  { followsHomeAssistant, hasFrame, hasModel, found, pictures }: Known,
  { steps }: FirstSetupWords,
): StepWords {
  switch (step) {
    case "language":
      return followsHomeAssistant
        ? steps.language.asHomeAssistant
        : steps.language.found;
    case "folders": {
      const { empty, firstPicture, question, more, note } = steps.folders;
      if (found.is === "nothing") {
        return empty;
      }
      if (found.is === "first-picture") {
        return firstPicture(found.folder !== "");
      }
      const text =
        found.is === "scanning"
          ? steps.folders.scanning
          : steps.folders.found(pictures);
      return { question, text, more, note };
    }
    case "frame":
      return hasFrame ? steps.frame.connected : steps.frame.none;
    case "model":
      return steps.model;
    case "sources":
      return steps.sources(hasModel);
    case "lists":
      return steps.lists(hasModel);
    case "ready":
      return steps.ready(hasModel, found.is !== "nothing");
  }
}
