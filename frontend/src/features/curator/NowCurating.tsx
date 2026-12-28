import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import CuratorSteps, { doingNow } from "./CuratorSteps";
import { thumbnailOf, type QueueStatus } from "./queueApi";
import { lookingAt } from "./queueWords";
import WorkPicture from "./WorkPicture";

/**
 * The works that the Curator looks at now: the first with its picture and steps,
 * the others with what it does now. On phones, only the first and how many more.
 * Without any, the last one that it finished.
 */
export default function NowCurating({ status }: { status: QueueStatus }) {
  const shared = useMessages(sharedMessages);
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
      <WorkPicture work={shown} className="max-sm:hidden" />
      <article
        className={`label-card queue-label ${first ? "queue-steps-label" : ""}`}
      >
        <p className="queue-soft queue-head">
          {first ? lookingAt(first) : "Last one"}
        </p>
        <h2 className="queue-title">{shown.title}</h2>
        {shown.artist && <p className="queue-artist">{shown.artist}</p>}
        {first && <CuratorSteps work={first} />}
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
                <div>
                  <b>{work.title}</b>
                  <span>{doingNow(work, shared)}</span>
                </div>
              </li>
            ))}
          </ul>
        </article>
      )}
    </section>
  );
}
