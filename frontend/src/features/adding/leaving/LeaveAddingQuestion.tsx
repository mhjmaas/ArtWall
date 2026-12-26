import QuestionDialog from "@/components/QuestionDialog";
import type { LeaveAdding } from "./useLeaving";

/** Asks whether what the user did with a picture may be lost. */
export default function LeaveAddingQuestion({ words, stay, leave }: LeaveAdding) {
  return (
    <QuestionDialog
      className="adding-question"
      title="Leave without adding it?"
      text={words}
      keepLabel="Stay"
      onKeep={stay}
      confirmLabel="Leave"
      onConfirm={leave}
    />
  );
}
