/** What each step of the first-time setup asks, beside its panel. */

import type { Step } from "./api";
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

const NOTHING_LOST =
  "You can leave this page. The Curator goes on, and your files never change.";

// Where the art is comes from how Artwall was installed (ART_ROOT).
const CHOSEN_ELSEWHERE =
  "Your art folder is chosen where Artwall is installed, not here.";
const FILE_HANDLING =
  "Artwall does not change or move your files while scanning or editing details. You can explicitly delete a whole work from the app.";

const works = (count: number) =>
  count === 1 ? "your work of art" : `${count.toLocaleString("en-GB")} works`;

/** While the Curator tries a few works. There may be more art after them. */
export function tryingWords(count: number, more: boolean): StepWords {
  return {
    question: "Watch it work",
    text: more
      ? `The Curator tries ${works(count)} first, so you can see how it goes about it before it does the rest.`
      : `The Curator looks at ${works(count)}, and you can see how it goes about it.`,
    points: [
      "It reads the file name and looks at the picture.",
      "It searches your sources, and compares their pictures with yours.",
      "It takes a title, artist and year only from a work it is sure of.",
      "It chooses a style and tags from your lists, and tells you why.",
    ],
    note: NOTHING_LOST,
  };
}

/** Once it is done with them. */
export function triedWords(count: number, more: boolean): StepWords {
  return {
    question: "How did it do?",
    text: `Look at what the Curator did with ${works(count)}${more ? ", before it does the rest" : ""}.`,
  };
}

/** What the steps depend on. */
interface Known {
  /** A Frame is connected. */
  hasFrame: boolean;
  /** The name of the Curator's model, or null without one. */
  model: string | null;
  found: ArtFound;
  /** The pictures that the catalog holds. */
  pictures: number | null;
}

export function stepWords(
  step: Exclude<Step, "tried">,
  { hasFrame, model, found, pictures }: Known,
): StepWords {
  switch (step) {
    case "folders":
      if (found.is === "nothing") {
        return {
          question: "Your art folder is empty",
          text: "That is fine. Add your first picture now, or go on and add art later.",
          more: CHOSEN_ELSEWHERE,
          note: FILE_HANDLING,
        };
      }
      if (found.is === "first-picture") {
        return {
          question: "Your first picture hangs",
          text: found.folder
            ? "Its folder is marked, as you said while adding it. You can change that here, or add another picture."
            : "You can change what it is on its own page, or add another picture.",
          note: FILE_HANDLING,
        };
      }
      return {
        question: "Which folders hold art?",
        text: found.is === "scanning"
          ? "Artwall is looking through your art folder. Once it is done, you mark the folders with art, or the whole library at once."
          : `Artwall found ${pictures?.toLocaleString("en-GB") ?? "your"} pictures. Mark the folders with art, or the whole library at once.`,
        more: "Everything else counts as other. It hangs on your wall too, but the Curator never looks at it.",
        note: `${CHOSEN_ELSEWHERE} ${FILE_HANDLING}`,
      };
    case "frame":
      return hasFrame
        ? {
            question: "Your Frame is connected",
            text: "You can now send any work to it, straight from its page.",
            more: "You can change its address or add another Frame later, in Settings.",
          }
        : {
            question: "Do you have a Frame TV?",
            text: "Connect your Samsung The Frame, and you can send any work to it, straight from its page.",
            more: "You can skip this. Your wall works without a TV, and you can connect one later in Settings.",
          };
    case "model":
      return {
        question: "Who does the work?",
        text: "The Curator is a language model that you connect. It suggests how to sort your art, looks works up, and fills in what it finds.",
        more: "You can skip this. Artwall works without it, and you can edit and look up details yourself.",
      };
    case "sources":
      return {
        question: "Where do details come from?",
        text: model
          ? "The Curator looks up titles, artists and years in these sources instead of guessing them. So can you, when you edit a work."
          : "When you edit a work, Artwall can look up its title, artist and year in these sources.",
        more: `WikiArt asks for free keys of your own, and often knows the style of a work too. The others work right away. Wikipedia is mainly there for more accurate descriptions, once a work is found.${model ? " Web search stays off until you add it." : ""}`,
      };
    case "lists":
      return {
        question: "How do you want to sort it?",
        text: model
          ? "Let the Curator suggest lists that fit your art, or start with these styles and tags."
          : "Start with these styles and tags, and add your own collections.",
        more: "The Curator chooses only from these lists. A sentence about what belongs in each helps it choose well.",
      };
    case "ready": {
      const hasArt = found.is !== "nothing";
      return {
        question:
          model && hasArt ? "The Curator can start" : "Your wall is ready",
        text: "You can change all of this later in Settings.",
        note: hasArt
          ? "New art? Add it from the wall, or copy it into your art folder."
          : undefined,
      };
    }
  }
}
