import { english } from "../writing";
import type { CodeWords } from "./list";

const { all, counted, plural } = english;

/** What each code of the server says. */
export const codes: CodeWords = {
  requests: {
    "not-accepted": "This is not something that Artwall can use.",
  },
  wall: {
    "artwork-not-found": "Artwall does not have this artwork any more.",
    "after-not-accepted": "The wall has changed since it was loaded.",
    "collections-not-accepted": "Artwall does not know this kind of collection.",
  },
  thumbnails: {
    "picture-file-missing": "The file of this picture is not there.",
    "thumbnail-not-made": "Artwall cannot make a small copy of this picture.",
  },
  scanning: {
    "art-folder-missing": ({ folder }) =>
      `Your art folder ${folder} is not there. Check that its drive or network share is connected, and that Artwall is set to the right folder.`,
    "art-folder-is-file": ({ folder }) =>
      `Your art folder ${folder} is a file. Set Artwall to the folder it is in.`,
    "no-art-found":
      "No art was found in your art folder, so the last catalog is kept.",
    "scan-failed":
      "Something went wrong while Artwall looked through your art folder. Artwall’s log has more.",
    "scan-cancelled": "Scan cancelled",
    "nothing-missing": "Nothing is missing any more, so nothing was removed.",
    "other-works-missing": ({ works, copies }) => {
      const missing = [
        works && counted(works, { one: "work", other: "works" }),
        copies && counted(copies, { one: "copy", other: "copies" }),
      ].filter((words) => words !== 0);
      const are = plural(works + copies, { one: "is", other: "are" });
      return `${all(missing)} ${are} missing now, so nothing was removed.`;
    },
  },
  "saved-searches": {
    "saved-search-name-missing": "Give the saved search a name.",
    "saved-search-exists": ({ name }) =>
      `A saved search named “${name}” exists already.`,
    "saved-search-not-found": ({ name }) =>
      `There is no saved search named “${name}” any more.`,
  },
  deleting: {
    "artwork-changed":
      "The artwork or its files changed, so nothing was deleted. Try again.",
    "files-not-deleted":
      "Artwall could not delete the artwork because its files could not be changed.",
  },
  folders: {
    "folder-not-there": () => "This folder is not in your art folder.",
  },
  "starting-over": {
    "catalog-not-copied":
      "Artwall could not save a copy of your catalog, so it did not start over. Your catalog, settings and keys are as they were. The disk may be full.",
    "not-everything-removed":
      "Your catalog is empty now, but Artwall could not remove everything else. Try again.",
  },
};
