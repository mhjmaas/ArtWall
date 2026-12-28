import { english } from "@/lib/language/writing";
import type { CodeWords } from "./list";
import { adding } from "./adding/en";
import { curator, curatorModel } from "./curator/en";
import { curatorEndings } from "./curator-endings/en";
import {
  curatorFailures,
  curatorReasons,
} from "./curator-failures/en";
import { curatorGaveUp, curatorNotes } from "./curator-notes/en";
import { curatorNow, curatorSteps } from "./curator-steps/en";
import { lookup } from "./lookup/en";
import { sending } from "./sending/en";
import { webSearch } from "./web-search/en";

const { allCounted, number, plural } = english;

/** What each code of the server says. */
export const codes: CodeWords = {
  adding,
  curator,
  "curator-model": curatorModel,
  "curator-now": curatorNow,
  "curator-steps": curatorSteps,
  "curator-failures": curatorFailures,
  "curator-reasons": curatorReasons,
  "curator-endings": curatorEndings,
  "curator-notes": curatorNotes,
  "curator-gave-up": curatorGaveUp,
  lookup,
  sending,
  "web-search": webSearch,
  requests: {
    "not-accepted": "This is not something that Artwall can use.",
    "request-left": "The request was closed.",
  },
  forms: {
    "text-expected": "Enter text.",
    "characters-not-shown": "Remove the characters that cannot be shown.",
    "text-too-long": ({ most }) => `Use at most ${number(most)} characters.`,
    "name-missing": "Enter a name.",
    "key-not-accepted":
      "A key has only letters, digits, and signs, without spaces.",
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
      const missing = allCounted(
        [works, { one: "work", other: "works" }],
        [copies, { one: "copy", other: "copies" }],
      );
      const are = plural(works + copies, { one: "is", other: "are" });
      return `${missing} ${are} missing now, so nothing was removed.`;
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
  editing: {
    "title-missing": "Enter a title.",
    "year-not-accepted": ({ first, last }) =>
      `Use a whole number from ${first} to ${last}.`,
    "kind-not-accepted": "Choose Art, AI image, or Other.",
    "names-expected": "Enter a list of names.",
    "name-too-long": ({ most }) =>
      `Use at most ${number(most)} characters for a name.`,
    "too-many-names": ({ most }) => `Use at most ${number(most)} names.`,
    "style-not-in-list": "Choose a style from the list, or none.",
    "style-found-too-long-ago":
      "This style was found too long ago. Look it up again, or choose one from the list.",
    "same-artist-changed":
      "This artist changed meanwhile, so nothing was saved. Look at the name again, and then save.",
    "nothing-to-save": "There is nothing to save.",
  },
  lists: {
    "list-not-there": "There is no such list.",
    "entry-not-there": "This list does not have it.",
    "suggestion-not-there": "The Curator does not suggest it.",
    "no-lists-suggested": "No suggestion of the Curator waits.",
    "style-exists": ({ name }) => `There is a style “${name}” already.`,
    "tag-exists": ({ name }) => `There is a tag “${name}” already.`,
    "collection-exists": ({ name }) =>
      `There is a collection “${name}” already.`,
  },
  folders: {
    "folder-not-there": () => "This folder is not in your art folder.",
  },
  language: {
    "language-not-offered": "Artwall does not have this language.",
  },
  "starting-over": {
    "catalog-not-copied":
      "Artwall could not save a copy of your catalog, so it did not start over. Your catalog, settings and keys are as they were. The disk may be full.",
    "not-everything-removed":
      "Your catalog is empty now, but Artwall could not remove everything else. Try again.",
  },
};
