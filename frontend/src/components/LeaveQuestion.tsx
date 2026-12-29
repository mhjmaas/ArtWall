import QuestionDialog from "./QuestionDialog";
import { useMessages } from "@/hooks/useMessages";
import type { UnsavedGuard } from "@/hooks/useUnsavedGuard";
import { sharedMessages } from "@/lib/language/messages";

interface LeaveQuestionProps {
  /** The number of unsaved changes. */
  count: number;
  guard: UnsavedGuard;
}

/** Asks whether unsaved changes may be lost, whichever way the user was leaving. */
export default function LeaveQuestion({ count, guard }: LeaveQuestionProps) {
  const { leaving } = useMessages(sharedMessages).forms;
  return (
    <QuestionDialog
      title={leaving.title}
      text={leaving.text(count)}
      keepLabel={leaving.stay}
      onKeep={guard.keepEditing}
      confirmLabel={leaving.leave}
      onConfirm={guard.discard}
    />
  );
}
