import type { ReactNode } from "react";

interface CardFootProps {
  /** The page scrolls as a whole, and not the card by itself. */
  aboveLedge?: boolean;
  children: ReactNode;
}

/**
 * Holds what finishes the work in a card, right where that is done. It stays in view
 * when the card scrolls. Smaller windows have the same controls on the ledge, see
 * useRoomForCardFoot and useLookup.
 */
export default function CardFoot({ aboveLedge = false, children }: CardFootProps) {
  return (
    <div
      className={`card-foot label-card ${aboveLedge ? "card-foot-above-ledge" : ""}`}
    >
      {children}
    </div>
  );
}
