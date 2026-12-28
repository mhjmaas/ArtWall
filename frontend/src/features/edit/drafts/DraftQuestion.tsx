import QuestionDialog from "@/components/QuestionDialog";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/edit/messages";
import type { DraftOffer } from "./useDraft";

/** Asks what to do with edits from before, once the form opens again. */
export default function DraftQuestion({ count, goOn, drop }: DraftOffer) {
  const words = useMessages(messages).draft;
  return (
    <QuestionDialog
      title={words.title}
      text={words.text(count)}
      keepLabel={words.goOn}
      onKeep={goOn}
      confirmLabel={words.drop(count)}
      onConfirm={drop}
    />
  );
}
