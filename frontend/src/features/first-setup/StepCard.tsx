import { useRef, type ReactNode } from "react";
import { useCardGlide } from "@/hooks/useCardGlide";
import type { Side } from "@/lib/motion";

interface StepCardProps {
  /** Tells apart everything that the card can show. */
  shown: string;
  from: Side | null;
  foot: ReactNode;
  children: ReactNode;
}

/** The label beside the words, which stays from step to step. What the step sets up
 * slides in, while the label glides to the height of that. */
export default function StepCard({
  shown,
  from,
  foot,
  children,
}: StepCardProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const wordsRef = useRef<HTMLDivElement>(null);
  useCardGlide(cardRef, wordsRef, shown, from !== null);

  return (
    <div
      ref={cardRef}
      className="first-setup-card gliding-card label-card"
    >
      <div className="first-setup-window">
        <div
          key={shown}
          ref={wordsRef}
          className="card-words"
          data-from={from ?? undefined}
        >
          {children}
        </div>
      </div>
      {foot}
    </div>
  );
}
