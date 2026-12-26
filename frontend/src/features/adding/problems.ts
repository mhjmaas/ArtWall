import { isRecord, RequestError } from "@/lib/api";

/** Why a picture cannot be added, in words for the user. */
export interface PictureProblem {
  title: string;
  advice: string;
  /** Said softly after the advice. */
  note: string;
  /** It is about this file, so only another one helps. */
  aboutFile: boolean;
}

/** As the server has it, in backend/src/artwall/adding/exceptions.py. */
const MAX_BYTES = 200_000_000;
const FILE_KINDS = ["format", "damaged", "too-large", "too-many-pixels"];

const megabytes = (bytes: number) => Math.ceil(bytes / 1_000_000);

/** Known before anything is sent, or null when the file is not too large. */
export function tooLarge(file: File): PictureProblem | null {
  return file.size > MAX_BYTES
    ? {
        title: `This file has ${megabytes(file.size).toLocaleString("en")} MB`,
        advice: "Artwall takes up to 200 MB.",
        note: "",
        aboutFile: true,
      }
    : null;
}

export const NO_ANSWER =
  "Artwall does not answer. Check that it is running and that this device is on your network.";

/** For a format that phones save and Artwall does not read. */
export function unreadable(format: "HEIC" | "AVIF"): PictureProblem {
  return {
    title: `Artwall cannot read ${format}`,
    advice: "Save the picture as JPEG first, and choose it again.",
    note: "",
    aboutFile: true,
  };
}

/** Tell a refusal by Artwall, whose answers have a kind, from any other failure. */
export function problemOf(error: unknown, file: File): PictureProblem {
  if (error instanceof RequestError && isRecord(error.detail)) {
    const { kind, title, advice, note } = error.detail;
    if (
      typeof kind === "string" &&
      typeof title === "string" &&
      typeof advice === "string" &&
      typeof note === "string"
    ) {
      return { title, advice, note, aboutFile: FILE_KINDS.includes(kind) };
    }
  }
  const title = "The picture did not arrive";
  if (error instanceof RequestError) {
    return {
      title,
      advice:
        error.status === 413
          ? `Something between this browser and Artwall, such as a proxy, does not let a file of ${megabytes(file.size)} MB through. Allow larger files there, or choose a smaller one.`
          : "Something went wrong in Artwall. Its log may tell more.",
      note: "",
      aboutFile: false,
    };
  }
  return {
    title,
    advice: NO_ANSWER,
    note: "",
    aboutFile: false,
  };
}
