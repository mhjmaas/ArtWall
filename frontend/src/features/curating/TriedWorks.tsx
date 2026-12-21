import { useEffect, useState, type ReactNode } from "react";
import { reasonOf } from "@/lib/api";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { requestWork } from "./api";
import { curatedRows } from "./origins";

interface TriedWorksProps {
  /** The works that the Curator tried, in their order. */
  ids: string[];
  /** How many works of art the Curator finished, to load them again as it
   * finishes more. */
  finished: number;
  /** The ways on. */
  children: ReactNode;
}

const loadAll = (ids: string[], signal: AbortSignal) =>
  Promise.allSettled(
    ids.map((id) => requestWork(id, signal)),
  );

/** How far the Curator is with the works it tries, in a sentence. */
function summary(works: CompleteArtwork[], of: number): string {
  const count = (status: CompleteArtwork["curation_status"]) =>
    works.filter(({ curation_status }) => curation_status === status).length;
  const waiting = count("waiting");
  if (waiting) {
    return `${of - waiting} of ${of} done. The Curator is still at work.`;
  }
  const unmatched = count("unable-to-match");
  const curated = `${count("curated")} curated`;
  return `${unmatched ? `${curated}, ${unmatched} without a match` : curated}. The Curator waits for you.`;
}

/** What it says of a work besides what changed, by its status. */
const STATUS_WORDS: Partial<Record<CompleteArtwork["curation_status"], string>> = {
  waiting: "Waiting for the Curator",
  "not-curated": "Not curated",
  "unable-to-match": "Unable to match",
};

/** The works that the Curator tried first: each picture, what changed and where
 * it came from, and its notes. */
export default function TriedWorks({
  ids,
  finished,
  children,
}: TriedWorksProps) {
  const [works, setWorks] = useState<CompleteArtwork[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void loadAll(ids, controller.signal).then((results) => {
      if (controller.signal.aborted) {
        return;
      }
      const failed = results.find((result) => result.status === "rejected");
      setProblem(
        failed ? `Some works could not be loaded. ${reasonOf(failed.reason)}` : null,
      );
      setWorks(
        results.flatMap((result) =>
          result.status === "fulfilled" ? [result.value] : [],
        ),
      );
    });
    return () => controller.abort();
  }, [ids, finished]);

  return (
    <section
      className="first-setup-panel label-card"
      aria-labelledby="tried-heading"
    >
      <h2 id="tried-heading">The first {ids.length} works</h2>
      <p className="first-setup-hint" role="status">
        {works ? summary(works, ids.length) : "Loading the works…"}
      </p>
      {problem && <p role="alert">{problem}</p>}
      <ul className="tried-works" aria-label="The works tried">
        {works?.map((work) => (
          <li key={work.id}>
            <img src={work.thumbnail_url} alt={work.title} />
            <div>
              <b>{work.title}</b>
              {work.artist && <span>{work.artist}</span>}
              {STATUS_WORDS[work.curation_status] && (
                <span className="tried-status">
                  {STATUS_WORDS[work.curation_status]}
                </span>
              )}
              {curatedRows(work).map(({ who, what }) => (
                <span key={`${who} ${what}`}>
                  {who}: {what}
                </span>
              ))}
              {work.curators_notes && (
                <span className="tried-notes">{work.curators_notes}</span>
              )}
            </div>
          </li>
        ))}
      </ul>
      <div className="first-setup-actions">{children}</div>
    </section>
  );
}
