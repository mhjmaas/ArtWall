import { isRecord } from "@/lib/guards";
import { RequestError } from "@/lib/requestErrors";
import { isUnanswered, refusedKind } from "@/features/adding/sending/refusals";

/** Why a picture cannot be added, in words for the user. */
export interface PictureProblem {
  title: string;
  advice: string;
  /** Said softly after the advice. */
  note: string;
  /** With the file, only another one helps. The folder is where all pictures go, and the
   * way is how this one gets to Artwall. */
  about: "file" | "folder" | "way";
  /** All of it, for where there is no heading. */
  sentence: string;
}

/** Put a problem together, which is about how the picture arrives unless told otherwise. */
function pictureProblem(
  title: string,
  advice: string,
  more: Partial<PictureProblem> = {},
): PictureProblem {
  return {
    title,
    advice,
    note: "",
    about: "way",
    sentence: `${title}. ${advice}`,
    ...more,
  };
}

/** As the server has it, in backend/src/artwall/adding/exceptions.py. */
const MAX_BYTES = 200_000_000;
const FILE_KINDS = ["format", "damaged", "too-large", "too-many-pixels"];

/** Rounded up, so that a file that is too large never has the limit itself. */
const megabytes = (bytes: number) => Math.ceil(bytes / 1_000_000);

/** Known before anything is sent, or null when the file is not too large. */
export function tooLarge(file: File): PictureProblem | null {
  return file.size > MAX_BYTES
    ? pictureProblem(
        `This file has ${megabytes(file.size).toLocaleString("en-GB")} MB`,
        "Artwall takes up to 200 MB.",
        { about: "file" },
      )
    : null;
}

export const TRYING_AGAIN = "Artwall does not answer. Trying again…";

export const NO_ANSWER =
  "Artwall does not answer. Check that it is running and that this device is on your network.";

/** As the server says it when it refuses to save, in exceptions.py too. */
const ART_FOLDER_EMPTY =
  "Your art folder is empty now, so its drive may not be connected. Check that, and try again.";

/** For a format that phones save and Artwall does not read. */
export function unreadable(format: "HEIC" | "AVIF"): PictureProblem {
  return pictureProblem(
    `Artwall cannot read ${format}`,
    "Save the picture as JPEG first, and choose it again.",
    { about: "file" },
  );
}

/** The page went away since the picture was sent, and the file with it. */
export const SENT_AWAY = pictureProblem(
  "Artwall does not have this picture any more",
  "Choose it again. What you filled in is still here.",
  { about: "file" },
);

const NOT_ARRIVED = "The picture did not arrive";

/** Tell a refusal by Artwall, whose answers have a kind, from any other failure. */
export function problemOf(
  error: unknown,
  /** Null when the page does not have it any more, and so does not send it. */
  file: File | null,
): PictureProblem {
  const kind = refusedKind(error);
  if (kind && error instanceof RequestError && isRecord(error.detail)) {
    const { title, advice, note } = error.detail;
    if (
      typeof title === "string" &&
      typeof advice === "string" &&
      typeof note === "string"
    ) {
      return pictureProblem(title, advice, {
        note,
        ...(FILE_KINDS.includes(kind) && { about: "file" }),
        ...(kind === "art-folder-empty" && {
          about: "folder",
          sentence: ART_FOLDER_EMPTY,
        }),
      });
    }
  }
  if (isUnanswered(error)) {
    return pictureProblem(NOT_ARRIVED, NO_ANSWER, {
      sentence:
        "The picture did not arrive, because Artwall does not answer. Check that it is running and that this device is on your network.",
    });
  }
  if (error instanceof RequestError && error.status === 413 && file) {
    const size = Math.max(1, Math.round(file.size / 1_000_000));
    const advice = `Something between this browser and Artwall, such as a proxy, does not let a file of ${size} MB through. Allow larger files there, or choose a smaller one.`;
    return pictureProblem(NOT_ARRIVED, advice, { sentence: advice });
  }
  return pictureProblem(
    NOT_ARRIVED,
    "Something went wrong in Artwall. Its log may tell more.",
  );
}
