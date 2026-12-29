import { codes } from "./codes/en";
import { en as forms } from "./forms/en";
import { en as frame } from "./frame/en";
import { en as headings } from "./headings/en";
import { en as labels } from "./labels/en";
import { en as page } from "./page/en";
import { en as wall } from "./wall/en";
import { english } from "./writing";

const { all, counted, number } = english;

/** What the shared parts say. */
export const en = {
  codes,
  labels,
  headings,
  forms,
  frame,
  page,
  wall,
  tryAgain: "Try again",
  pictureUnavailable: "Picture unavailable",
  number,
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
    /** What a newer Artwall tells, in a page that was open while it was updated. */
    newerCode:
      "Artwall was updated. Load this page again to read what it says here.",
    failed: (status: number) => `Request failed (${status})`,
    /** Only the browser knows why, and tells it in its own words. */
    noAnswer: (browsersWords: string) => browsersWords,
  },
  /** Frames by their names, inside a sentence. */
  frames: (names: string[]) => all(names.map((name) => `the ${name}`)),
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
