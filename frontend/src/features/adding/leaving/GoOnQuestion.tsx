import QuestionDialog from "@/components/QuestionDialog";
import type { PictureOffer } from "@/features/adding/usePictureToAdd";
import { messages } from "@/features/adding/language/messages";
import { useMessages } from "@/hooks/useMessages";
import { timePassed } from "./chosenWhen";

/** Asks whether to go on with a picture that was not added before. */
export default function GoOnQuestion({ chosenAt, goOn, drop }: PictureOffer) {
  const { goingOn } = useMessages(messages);
  return (
    <QuestionDialog
      title={goingOn.title}
      text={goingOn.chosen(timePassed(chosenAt, Date.now()))}
      keepLabel={goingOn.goOn}
      onKeep={goOn}
      confirmLabel={goingOn.drop}
      onConfirm={drop}
    />
  );
}
