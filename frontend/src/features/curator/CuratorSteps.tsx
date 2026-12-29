import { useRef } from "react";
import TakenStep from "@/components/TakenStep";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import { inPlainWords } from "@/lib/told";
import { useItemsGlide } from "./motion/useItemsGlide";
import { useStepKeys } from "./motion/useStepKeys";
import type { BusyWork, Doing } from "./queueApi";
import { messages, type QueueWords } from "./language/queue/messages";

/** How many pictures it has compared, and why that takes so long. */
function Compared({ done, of }: { done: number; of: number }) {
  const { now } = useMessages(messages);
  return (
    <div className="queue-compared appears">
      <div
        className="queue-bar"
        role="img"
        aria-label={now.compared(done, of)}
      >
        <i style={{ width: `${of ? (done / of) * 100 : 0}%` }} />
      </div>
      <p>
        <b>{now.pictures(done, of)}</b> {now.whyPictures}
      </p>
    </div>
  );
}

/** What it does now. Between two steps, the model decides what is next. */
export function doingNow(
  { doing, steps, is_translation }: BusyWork,
  { now, translating }: QueueWords,
  shared: SharedMessages,
): string {
  if (is_translation && !doing) {
    return translating.now.texts;
  }
  return doing ? inPlainWords(doing.told, shared) : steps.length ? now.thinking : now.starting;
}

const isCounted = (doing: Doing | null): doing is Doing & { done: number; of: number } =>
  doing !== null && doing.done !== null && doing.of !== null;

/** The latest steps that the Curator took with a work, and what it does now. They
 * fill the room that they get: older ones fade out at its top as more come, so that
 * nothing around them moves. */
export default function CuratorSteps({ work }: { work: BusyWork }) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const listRef = useRef<HTMLUListElement>(null);
  const keys = useStepKeys(work.steps);
  useItemsGlide(listRef, { duration: "--duration-lift" });
  return (
    <div className="queue-steps-room">
      <ul
        ref={listRef}
        className="queue-steps"
        aria-label={words.now.steps}
      >
        {work.steps.map((step, index) => (
          <TakenStep key={keys[index]} item={keys[index]} step={step} />
        ))}
        <li aria-current="step" data-item="now">
          <span className="connection-ring" aria-hidden="true" />
          {doingNow(work, words, shared)}
        </li>
      </ul>
      {isCounted(work.doing) && (
        <Compared done={work.doing.done} of={work.doing.of} />
      )}
    </div>
  );
}
