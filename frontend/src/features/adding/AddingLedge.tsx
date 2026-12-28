import type { ReactNode } from "react";
import { ChevronIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import { followInPage } from "@/lib/navigation/routing";
import { messages } from "./language/messages";

/** Where adding a picture was opened from, and leads back to. */
export interface WayOut {
  to: "wall" | "first-setup";
  href: string;
}

interface AddingLedgeProps {
  /** The way out, where the card has the buttons of the step. */
  out: (WayOut & { onOpen: () => void }) | null;
  /** What stands in the middle, which is mostly the step. */
  children?: ReactNode;
  /** The buttons of the step, where the card has no foot for them. */
  back?: ReactNode;
  wayOn?: ReactNode;
}

/** The ledge under a picture that is being added. */
export default function AddingLedge({
  out,
  children,
  back,
  wayOn,
}: AddingLedgeProps) {
  const { wayOut } = useMessages(messages);
  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <header className="adding-header">
      <div className="wall-ledge adding-ledge ledge">
        {out ? (
          <a
            href={out.href}
            className="button"
            aria-label={out.to === "wall" ? wayOut.toWall : undefined}
            onClick={followInPage(out.onOpen)}
          >
            <ChevronIcon back />
            {out.to === "wall" ? wayOut.wall : wayOut.toFirstSetup}
          </a>
        ) : (
          back
        )}
        {children}
        {!out && wayOn}
      </div>
    </header>
  );
}
