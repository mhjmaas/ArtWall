import { useRef } from "react";
import CuratorSteps, { doingNow } from "./CuratorSteps";
import Fading from "./motion/Fading";
import { useItemsGlide } from "./motion/useItemsGlide";
import { thumbnailOf, type QueueStatus } from "./queueApi";
import { lookingAt } from "./queueWords";
import WorkPicture from "./WorkPicture";

/**
 * The works that the Curator looks at now: the first with its picture and steps,
 * the others with what it does now. On phones, only the first and how many more.
 * Without any, the last one that it finished.
 */
export default function NowCurating({ status }: { status: QueueStatus }) {
  const sectionRef = useRef<HTMLElement>(null);
  const othersRef = useRef<HTMLUListElement>(null);
  useItemsGlide(sectionRef, { duration: "--duration-part" });
  useItemsGlide(othersRef, {
    duration: "--duration-lift",
    clipped: true,
    way: "up",
  });
  const [first, ...others] = status.busy;
  const last = status.finished[0];
  const shown = first ?? last;
  if (!shown) {
    return null;
  }
  return (
    <section
      ref={sectionRef}
      data-item="now"
      className={`queue-now ${others.length ? "queue-now-many" : ""}`}
      aria-label="What the Curator looks at"
    >
      <WorkPicture work={shown} className="max-sm:hidden" />
      <article
        className={`label-card gliding-card queue-label ${first ? "queue-steps-label" : ""}`}
        data-item="label"
      >
        <Fading
          about={`${shown.id} ${first ? "now" : "last"}`}
          className="queue-words"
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
        </Fading>
      </article>
      {others.length > 0 && (
        <article
          className="label-card gliding-card queue-label queue-also max-sm:hidden"
          data-item="also"
        >
          <h3>Also at work</h3>
          <ul ref={othersRef}>
            {others.map((work) => (
              <li key={work.id} data-item={work.id}>
                <img src={thumbnailOf(work.id)} alt="" />
                <div>
                  <b>{work.title}</b>
                  <span>{doingNow(work)}</span>
                </div>
              </li>
            ))}
          </ul>
        </article>
      )}
    </section>
  );
}
