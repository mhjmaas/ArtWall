import { createContext, useContext } from "react";
import type { InEveryLanguage, Language } from "@/lib/language/language";

/** The language of the page. Everything that has words follows it. */
export const LanguageContext = createContext<Language>("en");

/** Choose the messages of a feature, or the shared ones, in the page's language. */
export function useMessages<Messages>(
  messages: InEveryLanguage<Messages>,
): Messages {
  return messages[useContext(LanguageContext)];
}
