import {
  useCallback,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  LanguageChoiceContext,
  type LanguageChoice,
} from "@/hooks/useLanguage";
import { LanguageContext } from "@/hooks/useMessages";
import { chooseLanguage } from "@/lib/language/api";
import { isLanguage, pageLanguage } from "@/lib/language/language";
import { sharedMessages } from "@/lib/language/messages";

/**
 * Keep the page in the language of Artwall. The server writes that in the page, and tells
 * it with the events. A choice on this page shows at once, before it is kept.
 */
export default function LanguageProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [language, setLanguage] = useState(pageLanguage);
  const [served, setServed] = useState(language);
  const servedRef = useRef(served);
  // Choices that are not kept yet, one after the other, so that the last one stays.
  const choosingRef = useRef<Promise<void>>(Promise.resolve());
  const waitingRef = useRef(0);

  const told = useCallback<LanguageChoice["told"]>((next) => {
    if (isLanguage(next)) {
      servedRef.current = next;
      setServed(next);
      // What the user pressed last goes before what was so before that.
      if (waitingRef.current === 0) {
        setLanguage(next);
      }
    }
  }, []);
  const choose = useCallback<LanguageChoice["choose"]>(
    (next) => {
      setLanguage(next);
      waitingRef.current += 1;
      const keep = async () => {
        let kept = servedRef.current;
        try {
          await chooseLanguage(next);
          kept = next;
        } finally {
          waitingRef.current -= 1;
          told(kept);
        }
      };
      const keeping = choosingRef.current.then(keep, keep);
      choosingRef.current = keeping;
      return keeping;
    },
    [told],
  );

  useLayoutEffect(() => {
    document.documentElement.lang = language;
    document.title = sharedMessages[language].page.title;
  }, [language]);

  const choice = useMemo(
    () => ({ language, served, choose, told }),
    [language, served, choose, told],
  );
  return (
    <LanguageChoiceContext value={choice}>
      <LanguageContext value={language}>{children}</LanguageContext>
    </LanguageChoiceContext>
  );
}
