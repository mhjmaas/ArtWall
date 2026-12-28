import { useId, type Ref } from "react";
import type { Size } from "@/features/adding/crop/geometry";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "./language/messages";
import type { PictureToAdd } from "./pictureToAdd";
import { pictureProblemWords } from "./problems";
import type { NewWork } from "./useNewWork";
import type { TypedName } from "./savingApi";
import { savingProblemWords } from "./savingProblems";
import { useNameToGet } from "./useNameToGet";
import Wrong from "./Wrong";

/** What a crop leaves out of the photo, which is never in a new file. */
function leftOutOf({ hasDate, hasPlace }: PictureToAdd) {
  if (hasDate && hasPlace) {
    return "both";
  }
  return hasDate ? "date" : hasPlace ? "place" : null;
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
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages);
  const id = useId();
  const { folder, problem } = work;
  // In a new folder, every name is free.
  const inFolder = folder && !folder.isNew ? folder.path : null;
  const name = useNameToGet(picture.id, inFolder, typed, crop !== null);
  const { shown, problem: notSent } = picture;
  const fileProblem =
    // That it may hang already matters more than what became of the picture since.
    problem?.about === "file"
      ? savingProblemWords(problem, words, shared)
      : notSent && notSent.about !== "folder"
        ? pictureProblemWords(notSent, words, shared).sentence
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
      <h2 id={`${id}-file`}>{words.savedAs.title}</h2>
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
              ? words.savedAs.crop(crop.width, crop.height, leftOutOf(picture))
              : words.savedAs.whole(shown.width, shown.height)}
          </p>
        )
      )}
      {name?.numbered && (
        <p className="adding-say">{words.savedAs.numbered}</p>
      )}
    </div>
  );
}
