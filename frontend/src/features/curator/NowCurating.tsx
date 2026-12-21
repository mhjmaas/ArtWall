import { thumbnailOf, type BusyWork, type QueueStatus } from "./queueApi";

function Steps({ work }: { work: BusyWork }) {
  if (!work.steps.length) {
    return <p className="queue-soft">Starting…</p>;
  }
  return (
    <ul className="queue-steps" aria-label="Latest steps">
      {work.steps.map((step, index) => (
        // The same step can be taken twice in a row.
        <li key={`${index} ${step}`}>
          <span className="check-box" aria-hidden="true">
            <svg
              width="12"
              height="12"
              viewBox="0 0 12 12"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.4"
            >
              <path d="M1.5 6.5l3 3 6-7" />
            </svg>
          </span>
          {step}
        </li>
      ))}
    </ul>
  );
}

/**
 * The works that the Curator looks at now: the first with its picture and steps,
 * the others with their latest step. On phones, only the first and how many more.
 * Without any, the last one that it finished.
 */
export default function NowCurating({ status }: { status: QueueStatus }) {
  const [first, ...others] = status.busy;
  const last = status.finished[0];
  const shown = first ?? last;
  if (!shown) {
    return null;
  }
  return (
    <section
      className={`queue-now ${others.length ? "queue-now-many" : ""}`}
      aria-label="What the Curator looks at"
    >
      <div className="queue-picture max-sm:hidden">
        <img src={thumbnailOf(shown.id)} alt={shown.title} />
      </div>
      <article className="label-card queue-label">
        <p className="queue-soft queue-head">
          {first ? "Now looking at" : "Last one"}
        </p>
        <h2 className="queue-title">{shown.title}</h2>
        {shown.artist && <p className="queue-artist">{shown.artist}</p>}
        {first && <Steps work={first} />}
        {others.length > 0 && (
          <p className="queue-soft sm:hidden">
            and {others.length} more at the same time
          </p>
        )}
      </article>
      {others.length > 0 && (
        <article className="label-card queue-label queue-also max-sm:hidden">
          <h3>Also at work</h3>
          <ul>
            {others.map((work) => (
              <li key={work.id}>
                <img src={thumbnailOf(work.id)} alt="" />
                <b>{work.title}</b>
                <span>{work.steps.at(-1) ?? "Starting"}</span>
              </li>
            ))}
          </ul>
        </article>
      )}
    </section>
  );
}
