import { useRef } from "react";
import TakenStep from "@/components/TakenStep";
import { useItemsGlide } from "./motion/useItemsGlide";
import { useStepKeys } from "./motion/useStepKeys";
import type { BusyWork, Doing } from "./queueApi";
import { count } from "./queueWords";

/** How many pictures it has compared, and why that takes so long. */
function Compared({ done, of }: { done: number; of: number }) {
  return (
    <div className="queue-compared appears">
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
export function doingNow({ doing, steps }: BusyWork): string {
  return doing?.text ?? (steps.length ? "Thinking about what to do next" : "Starting");
}

const isCounted = (doing: Doing | null): doing is Doing & { done: number; of: number } =>
  doing !== null && doing.done !== null && doing.of !== null;

/** The latest steps that the Curator took with a work, and what it does now. They
 * fill the room that they get: older ones fade out at its top as more come, so that
 * nothing around them moves. */
export default function CuratorSteps({ work }: { work: BusyWork }) {
  const listRef = useRef<HTMLUListElement>(null);
  const keys = useStepKeys(work.steps);
  useItemsGlide(listRef, { duration: "--duration-lift" });
  return (
    <div className="queue-steps-room">
      <ul ref={listRef} className="queue-steps" aria-label="Latest steps">
        {work.steps.map((step, index) => (
          <TakenStep key={keys[index]} item={keys[index]} step={step} />
        ))}
        <li aria-current="step" data-item="now">
          <span className="connection-ring" aria-hidden="true" />
          {doingNow(work)}
        </li>
      </ul>
      {isCounted(work.doing) && (
        <Compared done={work.doing.done} of={work.doing.of} />
      )}
    </div>
  );
}
