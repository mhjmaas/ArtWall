import { useState, type ReactNode } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { followInPage } from "@/lib/navigation/routing";
import { asError, reasonOf } from "@/lib/requestErrors";
import { messages } from "@/features/curator/language/queue/messages";
import type { QueueLinks } from "@/features/curator/queueLinks";
import type { QueueStatus } from "@/features/curator/queueApi";
import { retryTranslating, type Retry } from "./translatingApi";

/** What an order for translations could not do, each with a way to try that again. While
 * an order for the same language runs, its counts tell that. */
export default function NotTranslated({
  status,
  links,
  onOrdered,
}: {
  status: QueueStatus;
  links: QueueLinks;
  /** The button that was pressed goes, and the focus has to go somewhere else. */
  onOrdered: () => void;
}) {
  const { language: shown } = useLanguage();
  const {
    translating: { problems: words },
  } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [asking, setAsking] = useState(false);
  const [problem, setProblem] = useState<Error | null>(null);
  const { translating: now } = status;
  const running = now?.is_order ? [now.language, ...now.after_that] : [];
  const told = status.untranslated.filter(
    ({ language }) => !running.includes(language),
  );
  if (told.length === 0 && !problem) {
    return null;
  }

  const retry = (language: string, label: string, what: Retry) => (
    <button
      type="button"
      className="text-link"
      aria-disabled={asking}
      onClick={() => {
        if (asking) {
          return;
        }
        setAsking(true);
        setProblem(null);
        retryTranslating(language, what)
          .then(onOrdered)
          .catch((reason: unknown) => setProblem(asError(reason)))
          .finally(() => setAsking(false));
      }}
    >
      {label}
    </button>
  );
  return (
    <div className="queue-problems">
      {told.map(({ language, works, names, unanswered }) => {
        const isShown = language === shown;
        const link = links.untranslated(language);
        return (
          <div key={language}>
            {works > 0 && (
              <Problem
                what={
                  isShown ? words.works(works) : words.worksTo(works, language)
                }
                more={words.keepWorks(works, language)}
              >
                {retry(language, words.againWorks(works), { what: "failed" })}
                <a
                  href={link.href}
                  className="text-link"
                  onClick={followInPage(link.onOpen)}
                >
                  {words.show(works)}
                </a>
              </Problem>
            )}
            {names > 0 && (
              <Problem
                what={
                  isShown ? words.names(names) : words.namesTo(names, language)
                }
                more={words.keepNames(names, language)}
              >
                {retry(language, words.againNames(names), { what: "names" })}
              </Problem>
            )}
            {unanswered.map(({ source, works: count, titles }) => (
              <Problem
                key={source}
                what={words.unanswered(count, titles, language, source)}
              >
                {retry(language, words.againWorks(count), {
                  what: "unanswered",
                  source,
                })}
              </Problem>
            ))}
          </div>
        );
      })}
      {problem && (
        <p role="alert" className="edit-problem">
          {words.notOrdered(reasonOf(problem, shared))}
        </p>
      )}
    </div>
  );
}

function Problem({
  what,
  more,
  children,
}: {
  what: string;
  more?: string;
  children: ReactNode;
}) {
  return (
    <section>
      <p>
        <b>{what}</b> {more}
      </p>
      <div className="queue-problem-links">{children}</div>
    </section>
  );
}
