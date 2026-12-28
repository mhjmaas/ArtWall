import { useContext } from "react";
import { LanguageContext } from "./useMessages";

/** Stands for a language that nobody told, as the server has it. */
const NOT_KNOWN = "und";

/**
 * Tell a screen reader the language of a text that is not in the language of the page,
 * by the `lang` of its element. It is undefined for a text that is, or whose language
 * is not known, which is read as the rest of the page.
 */
export function useLangOf(): (
  language: string | null | undefined,
) => string | undefined {
  const page = useContext(LanguageContext);
  return (language) =>
    language && language !== page && language !== NOT_KNOWN
      ? language
      : undefined;
}
