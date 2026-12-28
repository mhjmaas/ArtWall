import QuestionDialog from "@/components/QuestionDialog";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/edit/messages";
import type { DraftOffer } from "./useDraft";

/** Asks what to do with edits from before, once the form opens again. */
export default function DraftQuestion({
  count,
  language,
  goOn,
  drop,
}: DraftOffer) {
  const { language: page } = useLanguage();
  const words = useMessages(messages).draft;
  return (
    <QuestionDialog
      title={words.title}
      text={
        language === page ? words.text(count) : words.textIn(count, language)
      }
      keepLabel={words.goOn}
      onKeep={goOn}
      confirmLabel={words.drop(count)}
      onConfirm={drop}
    />
  );
}
