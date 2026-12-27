import { english } from "@/lib/language/writing";
import type { Missing } from "@/lib/scanApi";

const { ago, all, counted, plural } = english;

export const en = {
  /** For screen readers, as the name of a work on the wall. */
  work: (title: string, artist: string | null, frames: string | null) =>
    [title, artist ?? "artist unknown", frames && `on ${frames}`]
      .filter(Boolean)
      .join(", "),
  workLoading: "Artwork loading",
  onFrame: (name: string, title: string) => `On the ${name}: ${title}. Open it`,
  steps: { closer: "Step closer", back: "Step back" },
  map: {
    name: "Position along the wall",
    place: (position: string, section: string) => `${position}, ${section}`,
  },
  menu: "Menu",
  groups: {
    title: "Group the wall by",
    names: {
      folder: "Folder",
      style: "Style",
      artist: "Artist",
      year: "Year",
      tag: "Tag",
      collection: "Collection",
    },
    byFilters: "Your filters make the groups now.",
  },
  appearance: {
    title: "Appearance",
    names: { daylight: "Light", evening: "Dark", device: "Auto" },
  },
  catalog: {
    yourArt: "Your art",
    checked: (count: number, unit: "day" | "hour" | "minute") =>
      `Checked ${ago(count, unit)}`,
    checkedJustNow: "Checked just now",
    scanning: "Looking through your art folder…",
    behind: "Changes in your art folder may not be on the wall yet.",
    unwatched:
      "Artwall cannot notice changes in your art folder at the moment. Rescan after you change something there.",
    rescan: "Rescan",
  },
  missing: {
    /** What is missing, and that it can come back. */
    told: ({ works, copies }: Missing) => {
      const ofWorks = works
        ? { one: "copy of another work", other: "copies of other works" }
        : { one: "copy of a work", other: "copies of works" };
      const what = all(
        [
          works && counted(works, { one: "work", other: "works" }),
          copies && counted(copies, ofWorks),
        ].filter((words) => words !== 0),
      );
      return plural(works + copies, {
        one: `${what} is missing. Artwall keeps what it knows about it for when it is back.`,
        other: `${what} are missing. Artwall keeps what it knows about them for when they are back.`,
      });
    },
    remove: "Remove for good",
    removing: "Removing…",
    question: ({ works, copies }: Missing) => {
      const what = [
        works &&
          counted(works, { one: "missing work", other: "missing works" }),
        copies &&
          counted(copies, { one: "missing copy", other: "missing copies" }),
      ].filter((words) => words !== 0);
      return `Remove ${all(what)} for good?`;
    },
    /** What is lost, and what stays. */
    warning: ({ works, copies }: Missing) =>
      [
        works > 0 &&
          `What you filled in, your favorites and what the Curator found for ${plural(
            works,
            { one: "this missing work", other: "these missing works" },
          )} go, for everybody who uses this Artwall.`,
        copies > 0 &&
          plural(copies, {
            one: "The work of the missing copy stays, without the mark of that folder.",
            other:
              "The works of the missing copies stay, without the marks of those folders.",
          }),
        "This cannot be undone. If a drive is not connected, connect it instead.",
      ]
        .filter(Boolean)
        .join(" "),
    keep: (count: number) =>
      plural(count, { one: "Keep it", other: "Keep them" }),
  },
};
