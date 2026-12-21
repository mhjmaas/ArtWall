import type { ReactNode } from "react";
import type { StepWords } from "./stepWords";

interface FirstSetupPageProps {
  words: StepWords;
  /** Its number, of five; none for a page between the steps. */
  number: number | null;
  /** The ways on along the ledge. Without one, it is not offered. */
  onBack?: () => void;
  onSkip?: () => void;
  onNext?: () => void;
  onLater?: () => void;
  /** Why the last change did not work. */
  problem?: string | null;
  /** Other ways on, below the words. */
  ways?: ReactNode;
  children: ReactNode;
}

/** One step of the first-time setup: its question at the side, the panel beside
 * it, and the way back and on along the ledge. */
export default function FirstSetupPage({
  words,
  number,
  onBack,
  onSkip,
  onNext,
  onLater,
  problem,
  ways,
  children,
}: FirstSetupPageProps) {
  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div className="wall-surface first-setup">
      <header className="detail-header">
        <div className="wall-ledge form-ledge ledge">
          {onBack ? (
            <button type="button" className="button max-sm:px-3" onClick={onBack}>
              Back
            </button>
          ) : (
            <span className="first-setup-mark">Artwall</span>
          )}
          <p role="status" className="edit-count">
            {number === null ? "Trying the Curator" : `Step ${number} of 5`}
          </p>
          {onSkip && (
            <button type="button" className="button max-sm:px-3" onClick={onSkip}>
              Skip for now
            </button>
          )}
          {onNext && (
            <button
              type="button"
              className="button button-filled max-sm:px-3"
              onClick={onNext}
            >
              Next
            </button>
          )}
        </div>
      </header>
      <main className="first-setup-main">
        <div className="first-setup-say">
          <h1>{words.question}</h1>
          <p>{words.text}</p>
          {words.points && (
            <ul className="first-setup-points">
              {words.points.map((point) => (
                <li key={point}>{point}</li>
              ))}
            </ul>
          )}
          {words.more && <p className="max-sm:hidden">{words.more}</p>}
          {words.note && <p className="first-setup-note">{words.note}</p>}
          {problem && (
            <p className="first-setup-problem" role="alert">
              {problem}
            </p>
          )}
          {ways}
          {onLater && (
            <button
              type="button"
              className="text-link first-setup-later"
              onClick={onLater}
            >
              Finish later
            </button>
          )}
        </div>
        {children}
      </main>
    </div>
  );
}
