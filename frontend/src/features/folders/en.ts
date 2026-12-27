import { english } from "@/lib/language/writing";
import type { Folder, KindCounts } from "./api";

const { all, counted, number, plural } = english;

export const en = {
  /** How Settings and the first-time setup show the folders. */
  part: {
    name: "Folders",
    note: "What is art, and what is not",
    title: "What is in each folder",
    hint: "A folder follows the one around it until you mark it.",
  },
  loading: "Loading folders…",
  notLoaded: (why: string) => `The folders could not be loaded. ${why}`,
  notMarked: (why: string) => `The mark could not be saved. ${why}`,
  tryAgain: "Try again",
  list: "Folders",
  artRoot: (path: string) => `All of ${path}`,
  showFolders: (name: string) => `Show folders in ${name}`,
  holds: (name: string) => `What ${name} holds`,
  /** How many pictures a folder has, and how many of them are of another kind: by the
   * user's choice, or because of a copy in another folder. */
  pictures: ({ count, own, by_other_folder: byOthers }: Folder) =>
    [
      number(count),
      own && `${number(own)} set by you`,
      byOthers && `${number(byOthers)} set by another folder`,
    ]
      .filter(Boolean)
      .join(", "),
  /** How many works are art, and that the rest is never sent to a model. */
  summary: ({ art, "ai-image": aiImages, other }: KindCounts) => {
    const works = `${counted(art, { one: "work", other: "works" })} of art for the Curator.`;
    const rest = [
      aiImages && counted(aiImages, { one: "AI image", other: "AI images" }),
      other &&
        counted(other, { one: "other picture", other: "other pictures" }),
    ].filter((words) => words !== 0);
    if (rest.length === 0) {
      return works;
    }
    const are = plural(aiImages + other, { one: "is", other: "are" });
    return `${works} ${all(rest)} ${are} never sent to a model.`;
  },
};
