import { useId } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./language/messages";
import type { CuratorLogState } from "./useCuratorLog";

/** The Curator's log: its switch, the tasks it kept, and one of them in full. */
export default function LogPanel({ state }: { state: CuratorLogState }) {
  const { log, loadError, switchError, switching, flip, shownId, show } = state;
  const words = useMessages(messages).log;
  const noteId = useId();
  if (loadError) {
    return (
      <p role="alert" className="edit-problem">
        {words.notLoaded(loadError)}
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
          <span>{words.keep}</span>
          <small id={noteId}>
            {log.on ? words.whenOn : words.whenOff}
          </small>
        </span>
        <button
          type="button"
          className="switch"
          role="switch"
          aria-checked={log.on}
          aria-label={words.keepIt}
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
          <p className="log-empty">{words.empty}</p>
        ) : (
          <div className="log-columns">
            <ul className="list-names log-tasks" aria-label={words.tasks}>
              {log.tasks.map((task) => (
                <li key={task.id}>
                  <button
                    type="button"
                    aria-pressed={task.id === shownId}
                    onClick={() => show(task.id)}
                  >
                    <span className="list-name">
                      <b>{task.title}</b>
                      <small>
                        {words.task(task.started_at, task.result, task.seconds)}
                      </small>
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
  const words = useMessages(messages).log;
  const langOf = useLangOf();
  const { entries, entriesError } = state;
  if (entriesError) {
    return (
      <p role="alert" className="edit-problem">
        {words.taskNotLoaded(entriesError)}
      </p>
    );
  }
  return (
    <ol
      className="log-entries"
      aria-label={words.entries}
      aria-busy={!entries}
    >
      {entries?.map((entry, index) => (
        // The entries of a task never change, so their place is their key.
        <li key={index}>
          <b>
            {entry.who}
            {entry.seconds !== null && <span>{words.seconds(entry.seconds)}</span>}
          </b>
          {entry.text && <div className="log-text" lang={langOf("en")}>{entry.text}</div>}
        </li>
      ))}
    </ol>
  );
}
