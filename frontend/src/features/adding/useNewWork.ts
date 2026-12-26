import { useEffect, useRef, useState } from "react";
import { RequestError } from "@/lib/api";
import type { Kind, ToldDetails } from "@/lib/completeArtwork";
import { useStoredChoice } from "@/hooks/useStoredChoice";
import { thumbnailCache } from "@/lib/thumbnailCache";
import type { CropParts } from "@/features/adding/crop/geometry";
import type { PictureToAdd } from "./pictureToAdd";
import {
  isNewOrEmpty,
  savePicture,
  savingProblemOf,
  TurnedSinceError,
  type AddedPicture,
  type ChangedDetails,
  type FolderToChoose,
  type SavingProblem,
} from "./savingApi";
import type { ChosenPicture } from "./usePictureToAdd";
import {
  useFoldersToChoose,
  type FoldersToChoose,
} from "@/features/adding/folders/useFoldersToChoose";

/** The picture glides to its place on the page of the work, so it should be there. */
const THUMBNAIL_WAIT_MS = 1_500;
const THUMBNAIL_KEPT_MS = 10_000;

interface FoundProblem {
  file: File;
  problem: SavingProblem;
}

/** What stands in the way of saving, before anything is sent. */
type Missing = "folder" | "kind" | "holds";

export interface NewWork {
  list: FoldersToChoose;
  /** Null until one is chosen. */
  folder: FolderToChoose | null;
  chooseFolder: (folder: FolderToChoose) => void;
  /** The folder is new or empty, so its mark is asked and not the kind of the picture. */
  asksHolds: boolean;
  /** What the user said that such a folder holds, or null when it follows what tells it
   * already. */
  holds: Kind | null;
  /** What such a folder then holds, or null when nothing tells that yet. */
  heldKind: Kind | null;
  /** Say what it holds. Saying it again takes that back. */
  sayHolds: (kind: Kind) => void;
  /** Nobody marked the folder, and the user has not said what the picture is. */
  asksKind: boolean;
  /** What is missing, once the user tried to save without it. */
  missing: Missing | null;
  problem: SavingProblem | null;
  /** Counts how often saving was held up, so that the page shows by what. */
  stops: number;
  /** Tell whether something is missing, and have the page show it. */
  isHeldUp: () => boolean;
  /** Add the picture, with the details that belong to what it told. */
  save: (
    detailsFor: (told: ToldDetails) => ChangedDetails,
  ) => Promise<AddedPicture>;
  /** Have the page show why it was not saved. */
  failed: (error: unknown) => void;
}

interface NewWorkOptions {
  picture: PictureToAdd;
  /** What stays of it, or null when all of it does. */
  crop: CropParts | null;
  chosen: ChosenPicture;
  /** The one folder that the wall is filtered to, if it is exactly one. */
  wallFolder: string | null;
  /** What the user said that it is. Null: as its folder. */
  ownKind: Kind | null;
  /** It is being saved, so nothing can be changed. */
  saving: boolean;
}

const lastFolder = (stored: string | null) => stored;

/** Have the thumbnail of a work there before its page opens, if that is soon. */
async function awaitThumbnail({ artwork }: AddedPicture): Promise<void> {
  const hold = thumbnailCache.hold(artwork, "large", document.body);
  window.setTimeout(hold.release, THUMBNAIL_KEPT_MS);
  const waited = new Promise((resolve) =>
    window.setTimeout(resolve, THUMBNAIL_WAIT_MS),
  );
  await Promise.race([hold.entry.catch(() => undefined), waited]);
}

/** Where the picture goes, and saving it there. */
export function useNewWork({
  picture,
  crop,
  chosen,
  wallFolder,
  ownKind,
  saving,
}: NewWorkOptions): NewWork {
  const list = useFoldersToChoose(picture.shown !== null);
  const [usedLast, keepUsed] = useStoredChoice("artwall-added-to", lastFolder);
  // Undefined until the user chooses, because what it starts with has to be there.
  const [picked, pick] = useState<FolderToChoose>();
  const [holds, setHolds] = useState<Kind | null>(null);
  const [tried, setTried] = useState(false);
  // Of the file that was to be saved, and not of one that was chosen since.
  const [found, setFound] = useState<FoundProblem | null>(null);
  const isAnswered =
    (found?.problem.about === "kind" && ownKind !== null) ||
    (found?.problem.about === "holds" && holds !== null);
  const problem =
    found?.file === picture.file && !isAnswered ? found.problem : null;
  const setProblem = (next: SavingProblem | null) =>
    setFound(next && { file: picture.file, problem: next });
  const [stops, setStops] = useState(0);
  // What comes of a save is only for the page that waits for it.
  const openRef = useRef(true);
  useEffect(() => {
    openRef.current = true;
    return () => {
      openRef.current = false;
    };
  }, []);

  const there = (path: string | null) =>
    list.folders?.find((folder) => folder.path === path);
  const folder = picked ?? there(wallFolder) ?? there(usedLast) ?? null;
  const asksHolds = folder !== null && isNewOrEmpty(folder);
  const heldKind = asksHolds ? (holds ?? folder.kind) : null;
  const asksKind =
    folder !== null && !asksHolds && folder.kind === null && ownKind === null;
  const missing: Missing | null = !folder
    ? "folder"
    : asksHolds && !heldKind
      ? "holds"
      : asksKind
        ? "kind"
        : null;

  const stop = (reason: SavingProblem | null) => {
    setProblem(reason);
    setStops((count) => count + 1);
  };

  const send: NewWork["save"] = async (detailsFor) => {
    if (!folder) {
      throw new Error("No folder is chosen");
    }
    const saveIt = async () => {
      const received = await chosen.startSaving();
      if (crop && !picture.shown?.isPreview && received.needs_preview) {
        throw new TurnedSinceError();
      }
      const details = detailsFor(received.details);
      return savePicture(received.id, folder, holds, details, crop);
    };
    let saved;
    try {
      saved = await saveIt();
    } catch (error: unknown) {
      const isGone = error instanceof RequestError && error.status === 404;
      // Once the page was left, another picture may be there.
      if (!isGone || !openRef.current) {
        throw error;
      }
      // It waited for too long. The page still has the file.
      chosen.tryAgain();
      saved = await saveIt();
    }
    // Somebody else may have made the new one, with other capitals.
    return { ...saved, folder: saved.artwork.folder };
  };

  return {
    list,
    folder,
    chooseFolder: (next) => {
      if (saving) {
        return;
      }
      pick(next);
      if (next.path !== folder?.path) {
        setHolds(null);
        setTried(false);
        // One with the file stays.
        setProblem(problem?.about === "file" ? problem : null);
      }
    },
    asksHolds,
    holds,
    heldKind,
    sayHolds: (kind) => {
      if (!saving) {
        // The mark that it has already stays without being said.
        setHolds(kind === holds || kind === folder?.mark ? null : kind);
      }
    },
    asksKind,
    missing: tried ? missing : null,
    problem,
    stops,
    isHeldUp: () => {
      if (missing) {
        setTried(true);
        stop(null);
      }
      return missing !== null;
    },
    save: async (detailsFor) => {
      if (folder) {
        // It stays the chosen one, whatever the list says later.
        pick(folder);
      }
      setProblem(null);
      try {
        const added = await send(detailsFor);
        if (!added.already) {
          keepUsed(added.folder);
        }
        await awaitThumbnail(added);
        return added;
      } catch (error: unknown) {
        if (openRef.current) {
          chosen.stopSaving();
        }
        throw error;
      }
    },
    failed: (error) => {
      const reason = savingProblemOf(error);
      // What became of the file while it was sent, the picture tells itself.
      stop(chosen.hasProblem() ? null : reason);
      if (reason.about !== "file") {
        // It may be gone, or have lost its mark.
        list.reload();
      }
      if (folder && (reason.about === "kind" || reason.about === "holds")) {
        const count = reason.about === "holds" ? 0 : folder.count;
        pick({ ...folder, count, mark: null, kind: null });
        setTried(true);
      }
    },
  };
}
