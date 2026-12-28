import QuestionDialog from "@/components/QuestionDialog";
import { messages } from "@/features/adding/language/messages";
import { useMessages } from "@/hooks/useMessages";
import type { LeaveAdding } from "./useLeaving";

/** Asks whether what the user did with a picture may be lost. */
export default function LeaveAddingQuestion({ loses, stay, leave }: LeaveAdding) {
  const { leaving } = useMessages(messages);
  return (
    <QuestionDialog
      className="adding-question"
      title={leaving.title}
      text={leaving[loses]}
      keepLabel={leaving.stay}
      onKeep={stay}
      confirmLabel={leaving.leave}
      onConfirm={leave}
    />
  );
}
