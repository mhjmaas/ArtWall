import CheckMark from "@/components/CheckMark";
import { useLangOf } from "@/hooks/useLangOf";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { keptWords } from "@/lib/told";
import type { TriedWriting } from "./api";
import { messages } from "./language/messages";

/** The language that the model was tried in, when that is still the one of the page. */
function useTriedHere(writing: TriedWriting | null): TriedWriting | null {
  const { language } = useLanguage();
  return writing?.language === language ? writing : null;
}

/** The line that tells whether the model can write in the language of Artwall. In English
 * there is none, because everything that the model is told is in English. */
export function WritingLine({ writing }: { writing: TriedWriting | null }) {
  const { language } = useLanguage();
  const words = useMessages(messages).test;
  const shared = useMessages(sharedMessages);
  const tried = useTriedHere(writing);
  if (language === "en") {
    return null;
  }
  const note = tried
    ? tried.note && keptWords(tried.note, shared)
    : words.notTriedIn(language);
  return (
    <li data-missed={!tried?.passed || undefined}>
      <CheckMark checked={tried?.passed ?? false} />
      <span>
        {words.writes(
          { language, passed: tried && tried.passed },
          note,
          (hidden) => (
            <span className="sr-only">{hidden}</span>
          ),
          (small) => (
            <small>{small}</small>
          ),
        )}
      </span>
    </li>
  );
}

/** The made-up text beside what the model made of it, for the user to judge. */
export function WritingSample({ writing }: { writing: TriedWriting | null }) {
  const words = useMessages(messages).test;
  const langOf = useLangOf();
  const tried = useTriedHere(writing);
  if (!tried?.translation) {
    return null;
  }
  return (
    <div className="model-sample">
      <p lang={langOf("en")}>{tried.original}</p>
      <p lang={langOf(tried.translation_language)}>{tried.translation}</p>
      <small>{words.onlyYouCanTell}</small>
    </div>
  );
}
