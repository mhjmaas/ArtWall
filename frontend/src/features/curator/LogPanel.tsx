import { useId } from "react";
import type { LoggedTask } from "./api";
import type { CuratorLogState } from "./useCuratorLog";

/** When a task started: the time today, and the day as well before today. */
function startedAt(seconds: number): string {
  const started = new Date(seconds * 1000);
  const time = started.toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  if (started.toDateString() === new Date().toDateString()) {
    return time;
  }
  const day = started.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
  return `${day} ${time}`;
}

function tookText(seconds: number): string {
  const whole = Math.round(seconds);
  if (whole < 1) {
    return "less than a second";
  }
  return `${whole} second${whole === 1 ? "" : "s"}`;
}

const summary = (task: LoggedTask) =>
  `${startedAt(task.started_at)}, ${task.result}, ${tookText(task.seconds)}`;

/** The Curator's log: its switch, the tasks it kept, and one of them in full. */
export default function LogPanel({ state }: { state: CuratorLogState }) {
  const { log, loadError, switchError, switching, flip, shownId, show } = state;
  const noteId = useId();
  if (loadError) {
    return (
      <p role="alert" className="edit-problem">
        The Curator’s log could not be loaded. {loadError}
      </p>
    );
  }
  if (!log) {
    return null;
  }
  return (
    <div>
      <div className="switch-row">
        <span>
          <span>Keep a detailed log of the last 100 tasks</span>
          <small id={noteId}>
            {log.on
              ? "Switching it off removes what it kept."
              : "Off. Switch it on to find out why the Curator did something."}
          </small>
        </span>
        <button
          type="button"
          className="switch"
          role="switch"
          aria-checked={log.on}
          aria-label="Keep a detailed log"
          aria-describedby={noteId}
          aria-disabled={switching || undefined}
          onClick={flip}
        />
      </div>
      {switchError && (
        <p role="alert" className="edit-problem">
          {switchError}
        </p>
      )}
      {log.on &&
        (log.tasks.length === 0 ? (
          <p className="log-empty">
            No tasks yet. What the Curator does next shows here.
          </p>
        ) : (
          <div className="log-columns">
            <ul className="list-names log-tasks" aria-label="Tasks">
              {log.tasks.map((task) => (
                <li key={task.id}>
                  <button
                    type="button"
                    aria-pressed={task.id === shownId}
                    onClick={() => show(task.id)}
                  >
                    <span className="list-name">
                      <b>{task.title}</b>
                      <small>{summary(task)}</small>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
            <TaskEntries state={state} />
          </div>
        ))}
    </div>
  );
}

function TaskEntries({ state }: { state: CuratorLogState }) {
  const { entries, entriesError } = state;
  if (entriesError) {
    return (
      <p role="alert" className="edit-problem">
        This task could not be loaded. {entriesError}
      </p>
    );
  }
  return (
    <ol className="log-entries" aria-label="What happened" aria-busy={!entries}>
      {entries?.map((entry, index) => (
        // The entries of a task never change, so their place is their key.
        <li key={index}>
          <b>
            {entry.who}
            {entry.seconds !== null && <span>{entry.seconds.toFixed(1)} s</span>}
          </b>
          {entry.text && <div className="log-text">{entry.text}</div>}
        </li>
      ))}
    </ol>
  );
}
