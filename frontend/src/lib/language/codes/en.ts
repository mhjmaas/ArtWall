import type { CodeWords } from "./list";

/** What each code of the server says. */
export const codes: CodeWords = {
  requests: {
    "not-accepted": "This is not something that Artwall can use.",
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
