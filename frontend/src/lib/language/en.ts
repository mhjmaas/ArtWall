import { codes } from "./codes/en";
import { en as labels } from "./labels/en";

/** What the shared parts say. */
export const en = {
  codes,
  labels,
  requests: {
    failed: (status: number) => `Request failed (${status})`,
    /** Only the browser knows why, and tells it in its own words. */
    noAnswer: (browsersWords: string) => browsersWords,
  },
  markChoice: {
    folder: {
      kinds: { art: "Art", "ai-image": "AI images", other: "Other" },
      follows: (kind: string) => `${kind}, as the folder around it`,
    },
    picture: {
      kinds: { art: "Art", "ai-image": "AI image", other: "Other" },
      follows: (kind: string) => `${kind}, as its folder`,
    },
  },
};
