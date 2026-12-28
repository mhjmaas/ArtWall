import { english } from "@/lib/language/writing";

const { number } = english;

export const en = {
  field: "Folder",
  loading: "Loading your folders…",
  choose: "Choose a folder",
  chooseFirst: "Choose a folder first.",
  isNew: "A new folder. It is made when you add the picture.",
  isEmpty: "This folder is empty.",
  artRoot: "Your art folder itself",
  /** Under it in the list. */
  artRootNote: "Its works hang without a heading",
  noMark: "No mark",
  count: (works: number) => (works === 0 ? "Empty" : number(works)),
  find: "Find a folder",
  notLoaded: (why: string) => `The folders could not be loaded. ${why}`,
  noneCalled: (name: string) => `No folder is called “${name}”.`,
  list: "Folders",
  showIn: (folder: string) => `Show folders in ${folder}`,
  use: "Use this folder",
  /** What a new or empty folder holds. */
  holds: {
    question: "What does this folder hold?",
    missing: "Choose what this folder holds.",
    said: "This marks the folder, as in Settings.",
    marked: "It was marked before, and still is.",
    /** Empty for the art folder itself. */
    asAround: (folder: string) =>
      `As ${folder ? `“${folder}”` : "the art folder"}, the folder around it.`,
    later: "This counts for everything that you put in it later, too.",
  },
  /** Naming a new one. The folder that it goes in is empty for the art folder. */
  new: {
    start: "New folder",
    startIn: (folder: string) =>
      `New folder in ${folder ? `“${folder}”` : "your art folder"}`,
    name: "Name of the new folder",
    stop: "No new folder",
    in: (folder: string) =>
      `In ${folder ? `“${folder}”` : "your art folder"}. It is made when you add the picture.`,
    called: (name: string) => `It will be called “${name}”.`,
    isThere: (name: string) =>
      `“${name}” is there already, so the picture goes into that folder.`,
  },
};
