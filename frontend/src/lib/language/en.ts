import { codes } from "./codes/en";
import { en as headings } from "./headings/en";
import { en as labels } from "./labels/en";
import { english } from "./writing";

const { counted, number } = english;

/** What the shared parts say. */
export const en = {
  codes,
  labels,
  headings,
  works: (count: number) => counted(count, { one: "work", other: "works" }),
  /** Where a work hangs among the others. */
  places: {
    position: (place: number, total: number) =>
      `${number(place)} of ${number(total)}`,
    inSection: (section: string, position: string) => `${section}, ${position}`,
    noOthers: "No other works are left",
    noLongerAmong: (works: number) =>
      `No longer among ${counted(works, { one: "work", other: "works" })}`,
    noLongerIn: (section: string) => `No longer in ${section}`,
    noLongerInGroup: "No longer in this group",
  },
  requests: {
    failed: (status: number) => `Request failed (${status})`,
    /** Only the browser knows why, and tells it in its own words. */
    noAnswer: (browsersWords: string) => browsersWords,
  },
  markChoice: {
    folder: {
      kinds: labels.kinds,
      follows: (kind: string) => `${kind}, as the folder around it`,
    },
    picture: {
      kinds: { art: "Art", "ai-image": "AI image", other: "Other" },
      follows: (kind: string) => `${kind}, as its folder`,
    },
  },
};
