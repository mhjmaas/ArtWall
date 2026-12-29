import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { followInPage } from "@/lib/navigation/routing";
import { messages } from "@/features/curator/language/queue/messages";
import type { QueueLinks } from "@/features/curator/queueLinks";
import type { QueueStatus } from "@/features/curator/queueApi";
import { translatingFirst } from "@/features/curator/queueWords";
import type { Translated } from "./translatingApi";

/** What an order translated. */
export function TranslatedCount({ translated }: { translated: Translated }) {
  const { translating } = useMessages(messages);
  const { number } = useMessages(sharedMessages);
  const { works, names } = translated;
  const areNames = works === 0 && names > 0;
  return (
    <p className="queue-count">
      {number(areNames ? names : works)}{" "}
      <span>
        {areNames
          ? translating.countedNames(names)
          : translating.countedWorks(works)}
      </span>
    </p>
  );
}

/** How the works of an order are divided. Only those that failed have a wall of their
 * own. */
export function TranslatingTally({
  status,
  links,
}: {
  status: QueueStatus;
  links: QueueLinks;
}) {
  const { translating: words } = useMessages(messages);
  const { number } = useMessages(sharedMessages);
  const now = translatingFirst(status);
  if (!now?.works) {
    return null;
  }
  const missed = status.untranslated.find(
    ({ language }) => language === now.language,
  );
  const titles = (missed?.unanswered ?? []).reduce(
    (sum, one) => sum + one.titles,
    0,
  );
  const failed = missed?.works ?? 0;
  const link = links.untranslated(now.language);
  const failedCount = (
    <>
      {words.tally.failed}
      <b>{number(failed)}</b>
    </>
  );
  return (
    <div className="queue-tally">
      <p>
        {words.tally.done}
        <b>{number(now.done - now.failed)}</b>
      </p>
      <p>
        {words.tally.toDo}
        <b>{number(now.to_do)}</b>
      </p>
      {failed ? (
        <a href={link.href} onClick={followInPage(link.onOpen)}>
          {failedCount}
        </a>
      ) : (
        <p>{failedCount}</p>
      )}
      <p>
        {words.tally.noTitle}
        <b>{number(titles)}</b>
      </p>
    </div>
  );
}

/** What the Curator goes on with after what the page tells of first. */
export function WhatFollows({ status }: { status: QueueStatus }) {
  const {
    translating: { then },
  } = useMessages(messages);
  const now = status.translating;
  if (!now) {
    return null;
  }
  const lines = now.after_that.map((language) => then.goesOnIn(language));
  if (status.leads === "curating") {
    lines.unshift(
      now.to_do
        ? then.translates(now.to_do, now.language)
        : then.translatesNames(now.language),
    );
  } else if (status.counts.waiting) {
    lines.push(then.curates(status.counts.waiting));
  }
  return lines.map((line) => (
    <p key={line} className="queue-waits">
      {line}
    </p>
  ));
}
