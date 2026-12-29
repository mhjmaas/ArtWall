import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import {
  doneWords,
  offeredWords,
  restWords,
  runningWords,
  type PartWords,
} from "./boxWords";
import { isAnyWaiting } from "./api";
import { messages } from "./messages";
import { useTranslations } from "./useTranslations";

interface TranslationsBoxProps {
  /** Beside the model, only what is left of an order without one is offered. */
  only?: "the-rest";
  /** Opens the part of Settings with the Curator's model. Null when it has one, or when
   * that is not known yet. */
  onConnect: (() => void) | null;
  /** Opens the Curator's page, or null when it cannot be opened from here. */
  onOpenCurator: (() => void) | null;
}

/**
 * Offers to translate what works from before a switch lack in the language of Artwall,
 * or without a model, to fetch what the sources have. It tells how far that is, and what
 * is lacking afterwards. When nothing is, it only offers to translate again what the
 * Curator translated. It is not there for who never switched.
 */
export default function TranslationsBox({
  only,
  onConnect,
  onOpenCurator,
}: TranslationsBoxProps) {
  const { language } = useLanguage();
  const { status, problem, asking, order, stop } = useTranslations();
  const words = useMessages(messages);
  const boxRef = useRef<HTMLDivElement>(null);
  const pressedRef = useRef(false);
  const [isOrderedHere, setOrderedHere] = useState(false);
  const isRunning =
    status !== null &&
    (only ? isOrderedHere && status.orders.length > 0 : isAnyWaiting(status));

  // The button that was pressed is gone by now, and the focus with it.
  useLayoutEffect(() => {
    if (pressedRef.current) {
      pressedRef.current = false;
      boxRef.current?.focus({ preventScroll: true });
    }
  }, [isRunning]);

  // Right after a choice, the server still tells of the language before.
  const isOfPage = status?.language === language;
  const isOffered =
    isOfPage && (only ? status.can_do_the_rest : status.is_offered);
  const isDone = isOfPage && !only && status.can_translate_again;
  if (status === null || !(isRunning || isOffered || isDone)) {
    return null;
  }
  const canOrder = status.has_model || status.can_fetch;
  const isByCurator =
    status.by_itself !== null || status.orders.some((one) => one.by_curator);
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
  const connect = onConnect && !status.has_model && (
    <button type="button" className="text-link" onClick={onConnect}>
      {words.connect}
    </button>
  );
  const offer = only ? restWords(status, words) : offeredWords(status, words);
  const orderWords = only
    ? words.rest.translate(language)
    : status.has_model
      ? words.translate(language)
      : words.fetch;
  return (
    <div ref={boxRef} className="translations" tabIndex={-1}>
      {isRunning && (
        <Part {...runningWords(status, language, words)}>
          {isByCurator && onOpenCurator && (
            <button type="button" className="text-link" onClick={onOpenCurator}>
              {words.openCurator}
            </button>
          )}
          {isByCurator && !isOffered && connect}
          <button
            type="button"
            className="text-link"
            aria-disabled={asking}
            onClick={press(stop)}
          >
            {isByCurator ? words.stopTranslating : words.stop}
          </button>
        </Part>
      )}
      {isOffered && (
        <Part {...offer}>
          {canOrder && (
            <button
              type="button"
              className="button button-filled"
              aria-disabled={asking}
              onClick={press(() => {
                setOrderedHere(true);
                return order(language);
              })}
            >
              {orderWords}
            </button>
          )}
          {connect}
        </Part>
      )}
      {isDone && (
        <Part {...doneWords(status, words)}>
          {status.has_model && (
            <button
              type="button"
              className="text-link"
              aria-disabled={asking}
              onClick={press(() => order(language, true))}
            >
              {words.translateAgain}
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

/** One of the parts: what runs, what is offered, or that nothing is lacking. */
function Part({ title, lines, children }: PartWords & { children: ReactNode }) {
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
      {children && <div className="translations-actions">{children}</div>}
    </section>
  );
}
