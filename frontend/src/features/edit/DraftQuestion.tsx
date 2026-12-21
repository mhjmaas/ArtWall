import QuestionDialog from "@/components/QuestionDialog";
import type { DraftOffer } from "./useDraft";

/** Asks what to do with edits from before, once the form opens again. */
export default function DraftQuestion({ count, goOn, drop }: DraftOffer) {
  const [changes, them] =
    count === 1 ? ["1 change", "it"] : [`${count} changes`, "them"];
  return (
    <QuestionDialog
      title="Go on with your changes?"
      text={`You made ${changes} here before, and did not save ${them}.`}
      keepLabel="Go on"
      onKeep={goOn}
      confirmLabel={`Drop ${them}`}
      onConfirm={drop}
    />
  );
}
