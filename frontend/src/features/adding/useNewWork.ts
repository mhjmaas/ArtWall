import { useEffect, useRef, useState } from "react";
import { RequestError } from "@/lib/api";
import type { Kind } from "@/lib/completeArtwork";
import { useStoredChoice } from "@/hooks/useStoredChoice";
import { thumbnailCache } from "@/lib/thumbnailCache";
import type { PictureToAdd } from "./pictureToAdd";
import {
  savePicture,
  savingProblemOf,
  type AddedPicture,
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
type Missing = "folder" | "kind";

export interface NewWork {
  list: FoldersToChoose;
  /** Null until one is chosen. */
  folder: FolderToChoose | null;
  chooseFolder: (folder: FolderToChoose) => void;
  /** What the user said that it is. Null: as its folder. */
  ownKind: Kind | null;
  chooseKind: (kind: Kind | null) => void;
  /** Nobody marked the folder, and the user has not said what the picture is. */
  asksKind: boolean;
  /** What is missing, once the user tried to save without it. */
  missing: Missing | null;
  problem: SavingProblem | null;
  saving: boolean;
  /** Counts how often saving was held up, so that the page shows by what. */
  stops: number;
  save: () => void;
}

interface NewWorkOptions {
  picture: PictureToAdd;
  chosen: ChosenPicture;
  /** The one folder that the wall is filtered to, if it is exactly one. */
  wallFolder: string | null;
  onAdded: (added: AddedPicture) => void;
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

/** Where the picture goes and what it is, and saving it there. */
export function useNewWork({
  picture,
  chosen,
  wallFolder,
  onAdded,
}: NewWorkOptions): NewWork {
  const list = useFoldersToChoose(picture.shown !== null);
  const [usedLast, keepUsed] = useStoredChoice(
    "artwall-added-to",
    lastFolder,
  );
  // Undefined until the user chooses, because what it starts with has to be there.
  const [picked, pick] = useState<FolderToChoose>();
  const [ownKind, setOwnKind] = useState<Kind | null>(null);
  const [tried, setTried] = useState(false);
  // Of the file that was to be saved, and not of one that was chosen since.
  const [found, setFound] = useState<FoundProblem | null>(null);
  const problem = found?.file === picture.file ? found.problem : null;
  const setProblem = (next: SavingProblem | null) =>
    setFound(next && { file: picture.file, problem: next });
  const [saving, setSaving] = useState(false);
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
  const asksKind = folder !== null && folder.kind === null && ownKind === null;
  const missing = !folder ? "folder" : asksKind ? "kind" : null;

  const stop = (reason: SavingProblem | null) => {
    setProblem(reason);
    setStops((count) => count + 1);
  };

  const send = async (target: FolderToChoose): Promise<AddedPicture> => {
    const saveIt = async () => {
      const id = await chosen.startSaving();
      return savePicture(id, target.path, ownKind);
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
    return { ...saved, folder: target.path };
  };

  const save = async () => {
    if (saving) {
      return;
    }
    if (!folder || missing) {
      setTried(true);
      stop(null);
      return;
    }
    // It stays the chosen one, whatever the list says later.
    pick(folder);
    setProblem(null);
    setSaving(true);
    try {
      const added = await send(folder);
      if (!added.already) {
        keepUsed(folder.path);
      }
      await awaitThumbnail(added);
      if (openRef.current) {
        onAdded(added);
      }
    } catch (error: unknown) {
      if (!openRef.current) {
        return;
      }
      chosen.stopSaving();
      setSaving(false);
      const reason = savingProblemOf(error);
      // What became of the file while it was sent, the picture tells itself.
      stop(chosen.hasProblem() ? null : reason);
      if (reason.about !== "file") {
        // It may be gone, or have lost its mark.
        list.reload();
      }
      if (reason.about === "kind") {
        pick({ ...folder, mark: null, kind: null });
        setTried(true);
      }
    }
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
        setTried(false);
        // One with the file stays.
        setProblem(problem?.about === "file" ? problem : null);
      }
    },
    ownKind,
    chooseKind: (kind) => {
      if (!saving) {
        setOwnKind(kind);
        setProblem(problem?.about === "kind" ? null : problem);
      }
    },
    asksKind,
    missing: tried ? missing : null,
    problem,
    saving,
    stops,
    save: () => void save(),
  };
}
