import QuestionDialog from "@/components/QuestionDialog";
import type { PictureOffer } from "@/features/adding/usePictureToAdd";
import { timeAgo } from "./chosenWhen";

/** Asks whether to go on with a picture that was not added before. */
export default function GoOnQuestion({ chosenAt, goOn, drop }: PictureOffer) {
  return (
    <QuestionDialog
      title="Go on with it?"
      text={`You chose it ${timeAgo(chosenAt, Date.now())}.`}
      keepLabel="Go on"
      onKeep={goOn}
      confirmLabel="Drop it"
      onConfirm={drop}
    />
  );
}
