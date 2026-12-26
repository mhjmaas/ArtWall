import { useId, type Ref } from "react";
import { folderLabel } from "@/features/adding/folders/folderTree";
import type { Size } from "@/features/adding/crop/geometry";
import { count } from "./count";
import FolderHolds from "@/features/adding/folders/FolderHolds";
import type { PictureToAdd } from "./pictureToAdd";
import type { NewWork } from "./useNewWork";
import type { TypedName } from "./savingApi";
import { useNameToGet } from "./useNameToGet";

/** Say what a crop is saved as, and what it leaves out of the photo. */
function cropWords(crop: Size, { hasDate, hasPlace }: PictureToAdd): string {
  const left = [hasDate && "date", hasPlace && "place"].filter(Boolean);
  const without =
    left.length > 0 &&
    `The ${left.join(" and ")} of the photo ${left.length > 1 ? "are" : "is"} left out.`;
  const made = `A new JPEG of ${count(crop.width)} × ${count(crop.height)} pixels.`;
  return without ? `${made} ${without}` : made;
}

interface FileDestinationProps {
  picture: PictureToAdd;
  /** The size that a crop is saved with. Null: the picture is kept whole. */
  crop: Size | null;
  work: NewWork;
  /** What the file is named after. */
  typed: TypedName;
  saving: boolean;
  folderRef: Ref<HTMLButtonElement>;
  holdsRef: Ref<HTMLDivElement>;
  picking: boolean;
  onPick: () => void;
  /** The way back up to the kind, where that is asked above and out of view. */
  onAskKind: (() => void) | null;
}

/** Where the file of the picture goes, and what it is called there. */
export default function FileDestination({
  picture,
  crop,
  work,
  typed,
  saving,
  folderRef,
  holdsRef,
  picking,
  onPick,
  onAskKind,
}: FileDestinationProps) {
  const id = useId();
  const { folder, problem, missing, asksHolds, asksKind } = work;
  // In a new folder, every name is free.
  const inFolder = folder && !folder.isNew ? folder.path : null;
  const name = useNameToGet(picture.id, inFolder, typed, crop !== null);
  const loading = work.list.folders === null && work.list.error === null;
  const wrong =
    missing === "folder"
      ? "Choose a folder first."
      : problem?.about === "folder"
        ? problem.message
        : null;
  const { shown, problem: notSent } = picture;
  const fileProblem =
    (notSent && [`${notSent.title}.`, notSent.advice].join(" ")) ??
    (problem?.about === "file" ? problem.message : null);
  return (
    <>
      <div>
        <h2 id={`${id}-folder`}>Folder</h2>
        <button
          ref={folderRef}
          type="button"
          className="edit-input folder-button"
          data-none={folder === null || undefined}
          data-wrong={wrong !== null || undefined}
          aria-labelledby={`${id}-folder ${id}-path`}
          aria-describedby={wrong ? `${id}-wrong` : undefined}
          aria-expanded={picking}
          aria-disabled={saving}
          onClick={() => {
            if (!saving) {
              onPick();
            }
          }}
        >
          <span id={`${id}-path`}>
            {folder
              ? folderLabel(folder.path)
              : loading
                ? "Loading your folders…"
                : "Choose a folder"}
          </span>
          <svg width="10" height="6" viewBox="0 0 10 6" aria-hidden="true">
            <path d="M0 0h10L5 6z" fill="currentColor" />
          </svg>
        </button>
        {wrong && (
          <p id={`${id}-wrong`} className="adding-say" data-wrong role="alert">
            {wrong}
          </p>
        )}
        {!wrong && asksHolds && (
          <p className="adding-say">
            {folder?.isNew
              ? "A new folder. It is made when you add the picture."
              : "This folder is empty."}
          </p>
        )}
        {asksHolds && (
          <FolderHolds work={work} saving={saving} ref={holdsRef} />
        )}
        {asksKind && onAskKind && (
          <>
            <p className="adding-say">Nobody marked this folder yet.</p>
            <button type="button" className="text-link" onClick={onAskKind}>
              Choose the kind
            </button>
          </>
        )}
      </div>
      <div>
        <h2>Saved as</h2>
        <b className="file-to-be">{name?.name ?? picture.file.name}</b>
        {fileProblem ? (
          <p className="adding-say" data-wrong role="alert">
            {fileProblem}
          </p>
        ) : (
          shown && (
            <p className="adding-say">
              {crop
                ? cropWords(crop, picture)
                : `Your own file, unchanged, with ${count(shown.width)} × ${count(shown.height)} pixels.`}
            </p>
          )
        )}
        {name?.numbered && (
          <p className="adding-say">
            Another picture in this folder has this name, so this one gets a
            number.
          </p>
        )}
      </div>
    </>
  );
}
