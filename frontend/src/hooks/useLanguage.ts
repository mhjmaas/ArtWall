import { createContext, useContext } from "react";
import type { Language } from "@/lib/language/language";

export interface LanguageChoice {
  /** The language of the words of the page. */
  language: Language;
  /** The language that the server gives names and texts in. It is a moment behind the
   * other one after a choice on this page. */
  served: Language;
  /** Switch the whole Artwall. Fails when that could not be kept, and then the page is
   * back in the language that Artwall is in. */
  choose: (language: Language) => Promise<void>;
  /** The server told which language Artwall is in, as somebody else may have chosen. */
  told: (language: string) => void;
}

export const LanguageChoiceContext = createContext<LanguageChoice | null>(null);

export function useLanguage(): LanguageChoice {
  const choice = useContext(LanguageChoiceContext);
  if (!choice) {
    throw new Error("The page has no language");
  }
  return choice;
}
