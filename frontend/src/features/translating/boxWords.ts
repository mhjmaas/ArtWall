/** What the box about translations says: what is offered, and what runs. */

import type { ByItself, Translations } from "./api";
import type { messages } from "./messages";

type Words = (typeof messages)["en"];

export interface PartWords {
  title: string;
  lines: string[];
}

/** What waits without an order, when that is all. */
function byItselfWords(
  { works, languages, curator_waits_for: waits }: ByItself,
  words: Words,
): PartWords {
  return {
    title: words.byItself(works),
    lines: [
      words.byItselfTo(languages),
      ...(waits ? [words.curatorWaits[waits]] : []),
    ],
  };
}

/** What runs. The language is that of the page, which can be another one since. */
export function runningWords(
  { orders, by_itself: byItself }: Translations,
  language: string,
  words: Words,
): PartWords {
  const [first, ...others] = orders;
  if (!first) {
    return byItself ? byItselfWords(byItself, words) : { title: "", lines: [] };
  }
  const next = others.map((one) =>
    one.by_curator
      ? words.nextTranslated(one.language)
      : words.next(one.language),
  );
  if (byItself) {
    next.push(words.nextByItself(byItself.works));
  }
  const done =
    first.works > 0
      ? words.done(first.done, first.works)
      : words.namesDone(first.names_done, first.names);
  const sources = first.waits_for.length ? [words.waits(first.waits_for)] : [];
  if (!first.by_curator) {
    return {
      title: words.fetching(first.language),
      lines: [done, ...sources, ...next],
    };
  }
  const isStill = first.language !== language;
  const waits = first.curator_waits_for;
  return {
    title: isStill
      ? words.stillTranslating(first.language)
      : words.translating(first.language),
    lines: [
      done,
      ...(waits ? [words.curatorWaits[waits]] : []),
      ...sources,
      ...(isStill ? [words.untilStopped(first.language)] : []),
      ...next,
    ],
  };
}

/** What is lacking, and who can do something about it. */
export function offeredWords(status: Translations, words: Words): PartWords {
  const { language, can_fetch, has_model, unanswered } = status;
  const works = status.works_lacking ?? 0;
  const silent = unanswered.map((one) =>
    words.unanswered(one.works, one.source),
  );
  if (works === 0) {
    return {
      title: words.namesLacking(language),
      lines: [words.namesUntil(language)],
    };
  }
  const title = words.lacking(works, language);
  if (has_model) {
    return {
      title,
      lines: [
        words.worksUntil(language),
        words.takes(status.seconds, language),
        ...silent,
      ],
    };
  }
  return {
    title,
    lines: [
      can_fetch ? words.sourcesKnow(language) : words.sourcesTold(language),
      ...silent,
    ],
  };
}

/** Nothing is lacking. Without a model, nobody can translate anything again. */
export const doneWords = (
  { language, has_model }: Translations,
  words: Words,
): PartWords => ({
  title: words.allDone(language),
  lines: has_model ? [words.betterModel] : [],
});

/** What is left of an order without a model, beside the one that is connected now. */
export function restWords(
  { language, works_lacking }: Translations,
  words: Words,
): PartWords {
  return works_lacking
    ? { title: words.rest.title(language), lines: [words.rest.canDo] }
    : { title: words.namesLacking(language), lines: [words.rest.canDoNames] };
}
