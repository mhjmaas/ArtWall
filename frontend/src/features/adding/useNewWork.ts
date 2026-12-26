import { useEffect, useRef, useState } from "react";
import type { Kind } from "@/lib/completeArtwork";
import { useStoredChoice } from "@/hooks/useStoredChoice";
import { parentOf } from "@/lib/wallSections";
import { thumbnailCache } from "@/lib/thumbnailCache";
import type { CropParts } from "@/features/adding/crop/geometry";
import { refusedKind } from "@/features/adding/sending/refusals";
import {
  forgetKept,
  type KeptPicture,
} from "@/features/adding/leaving/keptPicture";
import {
  earlierKind,
  returningWork,
  type ReturningWork,
} from "@/features/adding/known/known";
import type { ReceivedPicture } from "./api";
import type { PictureToAdd } from "./pictureToAdd";
import type { PictureProblem } from "./problems";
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
  useWaitingSave,
  type WaitingSave,
} from "@/features/adding/sending/useWaitingSave";
import {
  useFoldersToChoose,
  type FoldersToChoose,
} from "@/features/adding/folders/useFoldersToChoose";

/** The picture glides to its place on the page of the work, so it should be there. */
const THUMBNAIL_WAIT_MS = 1_500;
const THUMBNAIL_KEPT_MS = 10_000;

interface FoundProblem {
  file: PictureToAdd["file"];
  problem: SavingProblem;
}

/** What stands in the way of saving, before anything is sent. */
type Missing = "folder" | "kind" | "holds";

export interface NewWork extends Omit<WaitingSave, "untilArrived"> {
  list: FoldersToChoose;
  /** Null until one is chosen. */
  folder: FolderToChoose | null;
  /** The one to keep for later, which is known before the folders have loaded. */
  folderToKeep: FolderToChoose | null;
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
  /** The missing work that comes back with the picture. */
  returning: ReturningWork | null;
  /** The kind that it keeps from an earlier folder. Null when the new one decides. */
  earlierKind: Kind | null;
  /** Nobody marked the folder, and the user has not said what the picture is. */
  asksKind: boolean;
  /** What is missing, once the user tried to save without it. */
  missing: Missing | null;
  problem: SavingProblem | null;
  /** Saving waited for the picture when that went wrong, so the user is taken to it. */
  waitedInVain: boolean;
  /** Counts how often saving was held up, so that the page shows by what. */
  stops: number;
  /** Tell whether something is missing, and have the page show it. */
  isHeldUp: () => boolean;
  /** Add the picture, with the details that belong to what is known of it. */
  save: (
    detailsFor: (received: ReceivedPicture) => ChangedDetails,
  ) => Promise<AddedPicture>;
  /** Have the page show why it was not saved. */
  failed: (error: unknown) => void;
}

interface NewWorkOptions {
  picture: PictureToAdd;
  /** What stays of it, or null when all of it does. */
  crop: CropParts | null;
  chosen: ChosenPicture;
  /** Where it went before the page went away. */
  kept: Pick<KeptPicture, "folder" | "holds"> | null;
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
  kept,
  wallFolder,
  ownKind,
  saving,
}: NewWorkOptions): NewWork {
  const list = useFoldersToChoose(picture.shown !== null);
  const [usedLast, keepUsed] = useStoredChoice("artwall-added-to", lastFolder);
  // Undefined until the user chooses, because what it starts with has to be there.
  const [picked, pick] = useState<FolderToChoose>();
  const [holds, setHolds] = useState<Kind | null>(kept?.holds ?? null);
  const [tried, setTried] = useState(false);
  // Of the file that was to be saved, and not of one that was chosen since.
  const [found, setFound] = useState<FoundProblem | null>(null);
  const isAnswered =
    (found?.problem.about === "kind" && ownKind !== null) ||
    (found?.problem.about === "holds" && holds !== null);
  const refused =
    found?.file === picture.file && !isAnswered ? found.problem : null;
  // The art folder can turn out to be empty while the picture is sent.
  const problem: SavingProblem | null =
    refused ??
    (picture.problem?.about === "folder"
      ? {
          about: "folder",
          message: picture.problem.sentence,
          unanswered: false,
        }
      : null);
  const setProblem = (next: SavingProblem | null) =>
    setFound(next && { file: picture.file, problem: next });
  const [inVain, setInVain] = useState<PictureProblem | null>(null);
  const [stops, setStops] = useState(0);
  // What comes of a save is only for the page that waits for it.
  const openRef = useRef(true);
  useEffect(() => {
    openRef.current = true;
    return () => {
      openRef.current = false;
    };
  }, []);

  const { untilArrived, ...waiting } = useWaitingSave(chosen);
  // Whether that one was added is not known.
  const lostRef = useRef<PictureToAdd["file"] | null>(null);

  // The folders were gone too when all art was, and are back once the picture is taken.
  const wasEmptyRef = useRef(false);
  const isEmpty = picture.problem?.about === "folder";
  const arrived = picture.id !== null;
  useEffect(() => {
    if (isEmpty) {
      wasEmptyRef.current = true;
    } else if (arrived && wasEmptyRef.current) {
      wasEmptyRef.current = false;
      list.reload();
    }
  }, [isEmpty, arrived]);

  const there = (path: string | null) =>
    list.folders?.find((folder) => folder.path === path);
  const before = kept?.folder;
  // A new one is not on the disk yet, but the folder that it goes in has to be.
  const canBeMade = before?.isNew && there(parentOf(before.path));
  const returning = returningWork(picture.known, crop !== null);
  const wasIn = returning?.was_in;
  const started = before
    ? // One that is gone is left empty.
      (there(before.path) ?? (canBeMade ? before : null))
    : ((wasIn?.is_there ? there(wasIn.folder) : undefined) ??
      there(wallFolder) ?? there(usedLast));
  const folder = picked ?? started ?? null;
  const asksHolds = folder !== null && isNewOrEmpty(folder);
  const heldKind = asksHolds ? (holds ?? folder.kind) : null;
  const earlier =
    returning && folder && earlierKind(returning, folder, asksHolds ? holds : null);
  const isKindKnown =
    returning !== null && (ownKind !== null || earlier !== null);
  const asksKind =
    folder !== null &&
    !asksHolds &&
    folder.kind === null &&
    ownKind === null &&
    !isKindKnown;
  const missing: Missing | null = !folder
    ? "folder"
    : asksHolds && !heldKind && !isKindKnown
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
      const received = await untilArrived();
      if (crop && !picture.shown?.isPreview && received.needs_preview) {
        throw new TurnedSinceError();
      }
      const saved = await savePicture(
        received.id,
        folder,
        holds,
        detailsFor(received),
        crop,
        // As the page showed it. What only the answer tells, the user sees first.
        returning !== null,
      );
      // Also when the page was left meanwhile.
      forgetKept(received.id);
      return saved;
    };
    let saved;
    try {
      saved = await saveIt();
    } catch (error: unknown) {
      const isGone = refusedKind(error) === "picture-gone";
      // Once the page was left, another picture may be there.
      if (!isGone || !openRef.current) {
        throw error;
      }
      // It waited for too long. The page still has the file.
      // Until it is there again, leaving lets go of it.
      chosen.stopSaving();
      chosen.lost();
      saved = await saveIt();
    }
    // Somebody else may have made the new one, with other capitals.
    return {
      ...saved,
      folder: saved.artwork.folder,
      afterLostAnswer: lostRef.current === picture.file,
    };
  };

  return {
    list,
    folder,
    folderToKeep: folder ?? (list.folders === null && before ? before : null),
    chooseFolder: (next) => {
      if (saving) {
        return;
      }
      pick(next);
      if (next.path !== folder?.path) {
        setHolds(null);
        setTried(false);
        // One with the file stays.
        setProblem(refused?.about === "file" ? refused : null);
        if (picture.problem?.about === "folder") {
          chosen.tryAgain();
        }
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
    returning,
    earlierKind: earlier,
    asksKind,
    missing: tried ? missing : null,
    problem,
    waitedInVain: inVain !== null && inVain === picture.problem,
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
    ...waiting,
    failed: (error) => {
      const reason = savingProblemOf(error);
      const notSent = chosen.problem();
      setInVain(notSent);
      if (reason.unanswered && !notSent) {
        lostRef.current = picture.file;
      }
      // What became of the file while it was sent, the picture tells itself.
      stop(notSent ? null : reason);
      if (refusedKind(error) === "known-otherwise") {
        // The form then follows, for the user to look at. Without an answer, trying
        // again tells the same.
        chosen.lookAgain().catch(() => undefined);
      }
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
