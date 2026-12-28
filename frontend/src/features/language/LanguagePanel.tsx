import { useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import {
  LANGUAGE_NAMES,
  LANGUAGES,
  type Language,
} from "@/lib/language/language";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import { messages } from "./messages";

interface LanguagePanelProps {
  /** The user pressed one, also when it cannot be kept. */
  onChosen?: () => void;
}

/** The choice of the language, which is saved for everybody as soon as it is made. */
export default function LanguagePanel({ onChosen }: LanguagePanelProps) {
  const { language, choose } = useLanguage();
  const { part, notChosen } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [problem, setProblem] = useState<Error | null>(null);
  const change = (next: Language) => {
    setProblem(null);
    onChosen?.();
    choose(next).catch((reason: unknown) => setProblem(asError(reason)));
  };
  return (
    <>
      <div 
        className="segments segments-stacked"
        role="radiogroup"
        aria-label={part.title}
      >
        {LANGUAGES.map((one) => (
          <label key={one} lang={one}>
            <input
              type="radio"
              name="language"
              checked={language === one}
              onChange={() => change(one)}
            />
            {LANGUAGE_NAMES[one]}
          </label>
        ))}
      </div>
      {problem && (
        <p role="alert" className="edit-problem">
          {notChosen(reasonOf(problem, shared))}
        </p>
      )}
    </>
  );
}
