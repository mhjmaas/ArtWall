import { useMessages } from "@/hooks/useMessages";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import KnownWork, { type DetailsOfWork, type OpenWork } from "./KnownWork";
import { messages } from "./messages";
import type { LongWait } from "./useLongWait";

/** The works that the picture shows too, in another file, with what can be done with each
 * of them. */
export interface WorksAlike {
  /** The closest first. Empty while nothing is known, too. */
  works: CompleteArtwork[];
  /** How long Artwall is looking for them already. */
  wait: LongWait;
  wayTo: (work: CompleteArtwork) => OpenWork | null;
  /** Null while the details of another one are in the form. */
  detailsOf: (work: CompleteArtwork) => DetailsOfWork | null;
}

/** Tells that the user may have the picture already, and leaves it to them. Until that is
 * known, it tells that Artwall is looking when that takes long. It is always in the page,
 * as KnownNote is. */
export default function AlikeNote({
  works,
  wait,
  wayTo,
  detailsOf,
}: WorksAlike) {
  const { alike } = useMessages(messages);
  return (
    <div role="status" className="known-status">
      {works.length === 0 && wait && (
        <p className="known-wait" data-ending={wait === "ending" || undefined}>
          {alike.looking}
        </p>
      )}
      {works.length > 0 && (
        <div className="known-note">
          <h2>{alike.title}</h2>
          <p>{alike.text}</p>
          {works.map((work) => (
            <KnownWork
              key={work.id}
              artwork={work}
              way={wayTo(work)}
              details={detailsOf(work)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
