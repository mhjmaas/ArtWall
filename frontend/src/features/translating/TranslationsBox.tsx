import { useLayoutEffect, useRef, type ReactNode } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import type { Translations } from "./api";
import { messages } from "./messages";
import { useTranslations } from "./useTranslations";

interface TranslationsBoxProps {
  /** Opens the part of Settings with the Curator's model. Null when it has one, or when
   * that is not known yet. */
  onConnect: (() => void) | null;
}

/**
 * Offers to fetch the titles and artists that works from before a switch lack in the
 * language of Artwall, tells how far that is, and what is lacking afterwards. It is not
 * there when nothing is, and for who never switched.
 */
export default function TranslationsBox({ onConnect }: TranslationsBoxProps) {
  const { language } = useLanguage();
  const { status, problem, asking, order, stop } = useTranslations();
  const words = useMessages(messages);
  const boxRef = useRef<HTMLDivElement>(null);
  const pressedRef = useRef(false);
  const isRunning = status !== null && status.orders.length > 0;

  // The button that was pressed is gone by now, and the focus with it.
  useLayoutEffect(() => {
    if (pressedRef.current) {
      pressedRef.current = false;
      boxRef.current?.focus({ preventScroll: true });
    }
  }, [isRunning]);

  // Right after a choice, the server still tells of the language before.
  const isOffered = status?.is_offered && status.language === language;
  if (status === null || !(isRunning || isOffered)) {
    return null;
  }
  const press = (action: () => Promise<boolean>) => async () => {
    if (asking) {
      return;
    }
    pressedRef.current = true;
    if ((await action()) === isRunning) {
      // The button is still there. Whoever orders or stops it later has the focus.
      pressedRef.current = false;
    }
  };
  return (
    <div ref={boxRef} className="translations" tabIndex={-1}>
      {isRunning && (
        <Part {...runningWords(status, words)}>
          <button
            type="button"
            className="text-link"
            aria-disabled={asking}
            onClick={press(stop)}
          >
            {words.stop}
          </button>
        </Part>
      )}
      {isOffered && (
        <Part {...offeredWords(status, words)}>
          {status.can_fetch && (
            <button
              type="button"
              className="button button-filled"
              aria-disabled={asking}
              onClick={press(() => order(language))}
            >
              {words.fetch}
            </button>
          )}
          {onConnect && (
            <button type="button" className="text-link" onClick={onConnect}>
              {words.connect}
            </button>
          )}
        </Part>
      )}
      {problem && (
        <p role="alert" className="edit-problem">
          {problem}
        </p>
      )}
    </div>
  );
}

type Words = (typeof messages)["en"];

interface PartWords {
  title: string;
  lines: string[];
}

function runningWords({ orders }: Translations, words: Words): PartWords {
  const [first, ...others] = orders;
  return {
    title: words.fetching(first.language),
    lines: [
      words.done(first.done, first.works),
      ...(first.waits_for.length ? [words.waits(first.waits_for)] : []),
      ...others.map((one) => words.next(one.language)),
    ],
  };
}

function offeredWords(status: Translations, words: Words): PartWords {
  const { language, can_fetch, unanswered } = status;
  return {
    title: words.lacking(status.works_lacking ?? 0, language),
    lines: [
      can_fetch ? words.sourcesKnow(language) : words.sourcesTold(language),
      ...unanswered.map((one) => words.unanswered(one.works, one.source)),
    ],
  };
}

/** One of the two: what runs, or what is offered. */
function Part({
  title,
  lines,
  children,
}: PartWords & { children: ReactNode }) {
  return (
    <section>
      {/* Only the title is announced, because the numbers change all the time. */}
      <p>
        <b role="status">{title}</b>
      </p>
      {lines.map((line, place) => (
        // Each line has its own place, and only its numbers change.
        <p key={place}>{line}</p>
      ))}
      <div className="translations-actions">{children}</div>
    </section>
  );
}
