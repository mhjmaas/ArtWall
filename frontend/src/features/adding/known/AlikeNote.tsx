import type { CompleteArtwork } from "@/lib/completeArtwork";
import KnownWork, { type DetailsOfWork, type OpenWork } from "./KnownWork";

/** The works that the picture shows too, in another file, with what can be done with each
 * of them. */
export interface WorksAlike {
  /** The closest first. Empty while nothing is known, too. */
  works: CompleteArtwork[];
  wayTo: (work: CompleteArtwork) => OpenWork | null;
  /** Null while the details of another one are in the form. */
  detailsOf: (work: CompleteArtwork) => DetailsOfWork | null;
}

/** Tells that the user may have the picture already, and leaves it to them. It is always
 * in the page, as KnownNote is. */
export default function AlikeNote({ works, wayTo, detailsOf }: WorksAlike) {
  return (
    <div role="status" className="known-status">
      {works.length > 0 && (
        <div className="known-note">
          <h2>You may have this already</h2>
          <p>You can add this one too, as a work of its own.</p>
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
