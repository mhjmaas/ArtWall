import TakenStep from "@/components/TakenStep";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import { inPlainWords } from "@/lib/told";
import type { BusyWork, Doing } from "./queueApi";
import { count } from "./queueWords";

/** How many pictures it has compared, and why that takes so long. */
function Compared({ done, of }: { done: number; of: number }) {
  return (
    <div className="queue-compared">
      <div
        className="queue-bar"
        role="img"
        aria-label={`${count(done)} of ${count(of)} pictures compared`}
      >
        <i style={{ width: `${of ? (done / of) * 100 : 0}%` }} />
      </div>
      <p>
        <b>
          {count(done)} of {count(of)} pictures.
        </b>{" "}
        No search found a clear match, so the Curator looks for the picture itself.
        That can take a few minutes.
      </p>
    </div>
  );
}

/** What it does now. Between two steps, the model decides what is next. */
export function doingNow(
  { doing, steps }: BusyWork,
  shared: SharedMessages,
): string {
  return doing ? inPlainWords(doing.told, shared) : (steps.length ? "Thinking about what to do next" : "Starting");
}

const isCounted = (doing: Doing | null): doing is Doing & { done: number; of: number } =>
  doing !== null && doing.done !== null && doing.of !== null;

/** The latest steps that the Curator took with a work, and what it does now. They
 * fill the room that they get: older ones fade out at its top as more come, so that
 * nothing around them moves. */
export default function CuratorSteps({ work }: { work: BusyWork }) {
  const shared = useMessages(sharedMessages);
  return (
    <div className="queue-steps-room">
      <ul className="queue-steps" aria-label="Latest steps">
        {work.steps.map((step, index) => (
          // The same step can be taken twice in a row.
          <TakenStep key={`${index} ${JSON.stringify(step.told)}`} step={step} />
        ))}
        <li aria-current="step">
          <span className="connection-ring" aria-hidden="true" />
          {doingNow(work, shared)}
        </li>
      </ul>
      {isCounted(work.doing) && (
        <Compared done={work.doing.done} of={work.doing.of} />
      )}
    </div>
  );
}
