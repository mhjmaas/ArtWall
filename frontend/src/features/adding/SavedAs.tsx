import { useId, type Ref } from "react";
import type { Size } from "@/features/adding/crop/geometry";
import { count } from "./count";
import type { PictureToAdd } from "./pictureToAdd";
import type { NewWork } from "./useNewWork";
import type { TypedName } from "./savingApi";
import { useNameToGet } from "./useNameToGet";
import Wrong from "./Wrong";

/** Say what a crop is saved as, and what it leaves out of the photo. */
function cropWords(crop: Size, { hasDate, hasPlace }: PictureToAdd): string {
  const left = [hasDate && "date", hasPlace && "place"].filter(Boolean);
  const without =
    left.length > 0 &&
    `The ${left.join(" and ")} of the photo ${left.length > 1 ? "are" : "is"} left out.`;
  const made = `A new JPEG of ${count(crop.width)} × ${count(crop.height)} pixels.`;
  return without ? `${made} ${without}` : made;
}

interface SavedAsProps {
  picture: PictureToAdd;
  /** The size that a crop is saved with. Null: the picture is kept whole. */
  crop: Size | null;
  work: NewWork;
  /** What the file is named after. */
  typed: TypedName;
  /** What is wrong comes from something that the user pressed. */
  afterPress: boolean;
  /** Gets the focus when something is wrong with the file. */
  ref: Ref<HTMLDivElement>;
}

/** What the file of the picture is called in its folder, and what is saved of it. */
export default function SavedAs({
  picture,
  crop,
  work,
  typed,
  afterPress,
  ref,
}: SavedAsProps) {
  const id = useId();
  const { folder, problem } = work;
  // In a new folder, every name is free.
  const inFolder = folder && !folder.isNew ? folder.path : null;
  const name = useNameToGet(picture.id, inFolder, typed, crop !== null);
  const { shown, problem: notSent } = picture;
  const fileProblem =
    // That it may hang already matters more than what became of the picture since.
    problem?.about === "file"
      ? problem.message
      : notSent && notSent.about !== "folder"
        ? notSent.sentence
        : null;
  return (
    <div
      ref={ref}
      role="group"
      className="saved-as outline-none"
      tabIndex={-1}
      aria-labelledby={`${id}-file`}
      aria-describedby={fileProblem ? `${id}-file-wrong` : undefined}
    >
      <h2 id={`${id}-file`}>Saved as</h2>
      <b className="file-to-be">{name?.name ?? picture.file.name}</b>
      {fileProblem ? (
        <Wrong
          key={fileProblem}
          id={`${id}-file-wrong`}
          afterPress={afterPress}
        >
          {fileProblem}
        </Wrong>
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
  );
}
