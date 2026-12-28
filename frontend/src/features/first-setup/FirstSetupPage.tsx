import { useRef, type ReactNode } from "react";
import CardFoot from "@/components/CardFoot";
import Logo from "@/components/Logo";
import { useMessages } from "@/hooks/useMessages";
import { useRoomForCardFoot } from "@/hooks/useRoomForCardFoot";
import type { Side } from "@/lib/motion";
import StepCard from "./StepCard";
import { messages } from "./messages";
import type { StepWords } from "./stepWords";
import { useWordsLeaving } from "./useWordsLeaving";

interface FirstSetupPageProps {
  /** Tells apart everything that the page can show. */
  shown: string;
  /** The side that it comes from. Null when nothing is to move. */
  from: Side | null;
  words: StepWords;
  /** Which step it is, and of how many. Null for a page between the steps. */
  place: { number: number; count: number } | null;
  /** The ways back and on. Without one, it is not offered. */
  onBack?: () => void;
  onSkip?: () => void;
  onNext?: () => void;
  onLater?: () => void;
  /** Why the last change did not work. */
  problem?: string | null;
  /** Other ways on, below the words. */
  ways?: ReactNode;
  /** What passes on the wall, behind everything else. */
  behind?: ReactNode;
  /** What it shows has labels of its own. */
  ownLabels?: boolean;
  /** What the step sets up. Null while it loads. */
  children: ReactNode;
}

/** One step of the first-time setup: its question at the side, the panel beside
 * it, and the way back and on at the foot of that, or along the ledge. */
export default function FirstSetupPage({
  shown,
  from,
  words,
  place,
  onBack,
  onSkip,
  onNext,
  onLater,
  problem,
  ways,
  behind,
  ownLabels = false,
  children,
}: FirstSetupPageProps) {
  const say = useMessages(messages);
  const mainRef = useRef<HTMLElement>(null);
  const wordsRef = useRef<HTMLDivElement>(null);
  useWordsLeaving(mainRef, wordsRef, shown, from !== null);
  const roomForFoot = useRoomForCardFoot();
  const back = onBack && (
    <button type="button" className="button max-sm:px-3" onClick={onBack}>
      {say.back}
    </button>
  );
  const forward = (
    <>
      {onSkip && (
        <button type="button" className="button max-sm:px-3" onClick={onSkip}>
          {say.skip}
        </button>
      )}
      {onNext && (
        <button
          type="button"
          className="button button-filled max-sm:px-3"
          onClick={onNext}
        >
          {say.next}
        </button>
      )}
    </>
  );

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div className="wall-surface first-setup">
      {behind}
      <Logo place="corner" />
      <header className="detail-header">
        <div className="wall-ledge form-ledge cards-ledge ledge">
          {(!roomForFoot && back) || (
            // With room for the foot, the logo is on the wall instead.
            <span className="first-setup-mark">{!roomForFoot && <Logo />}</span>
          )}
          <p role="status" className="edit-count">
            {place ? say.step(place.number, place.count) : say.tryingCurator}
          </p>
          {!roomForFoot && forward}
        </div>
      </header>
      <main ref={mainRef} className="first-setup-main">
        <div className="first-setup-side">
          <div
            key={shown}
            ref={wordsRef}
            className="first-setup-say"
            data-arrives={from !== null || undefined}
          >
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
                {say.later}
              </button>
            )}
          </div>
        </div>
        <div className="first-setup-column">
          {ownLabels ? (
            <div key={shown} className="card-words" data-from={from ?? undefined}>
              {children}
            </div>
          ) : (
            children && (
              <StepCard
                shown={shown}
                from={from}
                foot={
                  roomForFoot &&
                  (onBack || onSkip || onNext) && (
                    <CardFoot aboveLedge>
                      {back && <div className="mr-auto">{back}</div>}
                      {forward}
                    </CardFoot>
                  )
                }
              >
                {children}
              </StepCard>
            )
          )}
        </div>
      </main>
    </div>
  );
}
