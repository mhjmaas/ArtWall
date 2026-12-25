import type { ReactNode } from "react";
import { ChevronIcon } from "@/components/icons";
import { followInPage } from "@/lib/navigation/routing";

interface AddingLedgeProps {
  /** The way to the wall, where the card has the buttons of the step. */
  wall: { href: string; onOpen: () => void } | null;
  /** What stands in the middle, which is mostly the step. */
  children?: ReactNode;
  /** The buttons of the step, where the card has no foot for them. */
  back?: ReactNode;
  wayOn?: ReactNode;
}

/** The ledge under a picture that is being added. */
export default function AddingLedge({
  wall,
  children,
  back,
  wayOn,
}: AddingLedgeProps) {
  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <header className="adding-header">
      <div className="wall-ledge adding-ledge ledge">
        {wall ? (
          <a
            href={wall.href}
            className="button"
            aria-label="Back to wall"
            onClick={followInPage(wall.onOpen)}
          >
            <ChevronIcon back />
            Wall
          </a>
        ) : (
          back
        )}
        {children}
        {!wall && wayOn}
      </div>
    </header>
  );
}
