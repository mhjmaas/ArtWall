import { useRef } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import CuratorSteps, { doingNow } from "./CuratorSteps";
import { messages } from "./language/queue/messages";
import Fading from "./motion/Fading";
import { useItemsGlide } from "./motion/useItemsGlide";
import { thumbnailOf, type BusyWork, type QueueStatus } from "./queueApi";
import { translatingFirst } from "./queueWords";
import type { TranslatingNow } from "@/features/curator/translating/translatingApi";
import WorkPicture from "./WorkPicture";

/**
 * The works that the Curator looks at now: the first with its picture and steps,
 * the others with what it does now. On phones, only the first and how many more.
 * Without any, what is done for many works together before they have their turn, or the
 * last one that it finished.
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
  const langOf = useLangOf();
  const words = useMessages(messages);
  const { now, translating } = words;
  const shared = useMessages(sharedMessages);
  const [first, ...others] = status.busy;
  const above = ({ is_translation, minutes }: BusyWork) =>
    is_translation
      ? translating.now.translating(minutes)
      : now.lookingAt(minutes);
  const last = status.finished[0];
  const shown = first ?? last;
  const together = first ? null : translatingFirst(status);
  if (
    together &&
    together.step !== "works" &&
    ["working", "pausing"].includes(status.state)
  ) {
    return <NowTogether now={together} />;
  }
  if (!shown) {
    return null;
  }
  return (
    <section
      ref={sectionRef}
      data-item="now"
      className={`queue-now ${others.length ? "queue-now-many" : ""}`}
      aria-label={now.name}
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
            {first ? above(first) : now.last}
          </p>
          <h2 className="queue-title" lang={langOf(shown.title_language)}>
            {shown.title}
          </h2>
          {shown.artist && <p className="queue-artist">{shown.artist}</p>}
          {first && <CuratorSteps work={first} />}
          {others.length > 0 && (
            <p className="queue-soft sm:hidden">{now.others(others.length)}</p>
          )}
        </Fading>
      </article>
      {others.length > 0 && (
        <article
          className="label-card gliding-card queue-label queue-also max-sm:hidden"
          data-item="also"
        >
          <h3>{now.alsoAtWork}</h3>
          <ul ref={othersRef}>
            {others.map((work) => (
              <li key={work.id} data-item={work.id}>
                <img src={thumbnailOf(work.id)} alt="" />
                <div>
                  <b lang={langOf(work.title_language)}>{work.title}</b>
                  <span>{doingNow(work, words, shared)}</span>
                </div>
              </li>
            ))}
          </ul>
        </article>
      )}
    </section>
  );
}

/** What is done for all works of an order at the same time: fetching what the sources
 * have, and then the names of artists and lists. There is no picture for that. */
function NowTogether({ now }: { now: TranslatingNow }) {
  const { now: words, translating } = useMessages(messages);
  const isFetching = now.step === "sources";
  return (
    <section className="queue-now" data-item="now" aria-label={words.name}>
      <article className="label-card gliding-card queue-label">
        <p className="queue-soft queue-head">
          {isFetching
            ? translating.now.fetching
            : translating.now.translating(0)}
        </p>
        <h2 className="queue-title">
          {isFetching ? translating.now.fromSources : translating.now.names}
        </h2>
        {!isFetching && (
          <p className="queue-artist">
            {translating.namesDone(now.names_done, now.names)}
          </p>
        )}
      </article>
    </section>
  );
}
