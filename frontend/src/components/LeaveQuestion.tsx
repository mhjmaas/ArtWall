import QuestionDialog from "./QuestionDialog";
import type { UnsavedGuard } from "@/hooks/useUnsavedGuard";

interface LeaveQuestionProps {
  /** The number of unsaved changes. */
  count: number;
  guard: UnsavedGuard;
}

/** Asks whether unsaved changes may be lost, whichever way the user was leaving. */
export default function LeaveQuestion({ count, guard }: LeaveQuestionProps) {
  return (
    <QuestionDialog
      title="Leave without saving?"
      text={`${count === 1 ? "1 change is" : `${count} changes are`} not saved yet.`}
      keepLabel="Keep editing"
      onKeep={guard.keepEditing}
      confirmLabel="Discard"
      onConfirm={guard.discard}
    />
  );
}
