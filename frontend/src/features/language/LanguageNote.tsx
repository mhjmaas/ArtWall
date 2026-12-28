import { useLanguage } from "@/hooks/useLanguage";
import { LANGUAGE_NAMES } from "@/lib/language/language";
import { messages } from "./messages";

/** The language in the menu of Settings. Beside another one than English stands the
 * English word for it, for somebody who cannot read the rest of the menu. */
export default function LanguageNote() {
  const { language } = useLanguage();
  const name = LANGUAGE_NAMES[language];
  return language === "en" ? (
    name
  ) : (
    <>
      <span lang="en">{messages.en.part.name}</span>: {name}
    </>
  );
}
