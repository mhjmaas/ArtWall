import { useRef, type ReactNode, type RefObject } from "react";
import { usePageKeys } from "@/lib/keyboard";
import { useKeyboardSpace } from "@/hooks/useKeyboardSpace";
import { RandomLedgeButton, RandomNotice } from "@/features/random-work/RandomWork";
import { isPlainLeftClick } from "@/lib/navigation/routing";
import type { RandomWork } from "@/features/random-work/useRandomWork";
import type { SwipeHandlers } from "@/features/detail/useSwipe";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./language/messages";

interface DetailPageProps {
  /** The address of the wall with the active filters. */
  wallHref: string;
  onClose: () => void;
  /** What Escape does, when that is not going back to the wall. */
  onEscape?: () => void;
  random: RandomWork;
  /** The way to the artworks before and after this one. */
  navigation?: ReactNode;
  /** Controls that sit on the ledge while the label hangs below the artwork. */
  ledgeActions?: ReactNode;
  /** Takes the place of everything on the ledge while the label hangs below. */
  ledgeTask?: ReactNode;
  /** The details are being edited, so the ledge only leads back to the wall. */
  editing?: boolean;
  /** The details are being saved, so the page cannot be left. */
  saving?: boolean;
  /** Takes the place of the whole ledge, where a form has no foot of its own. */
  formLedge?: ReactNode;
  /** A small label just above the ledge. */
  notice?: ReactNode;
  mainRef?: RefObject<HTMLElement | null>;
  /** Another page is open over this one, which waits as it is. */
  covered?: boolean;
  /** Notices a sideways swipe anywhere on the wall, above the ledge. */
  swipe?: SwipeHandlers;
  children: ReactNode;
}

/** One stretch of wall for a single artwork, above a ledge with the way back. */
export default function DetailPage({
  wallHref,
  onClose,
  onEscape = onClose,
  random,
  navigation,
  ledgeActions,
  ledgeTask,
  editing = false,
  saving = false,
  formLedge,
  notice,
  mainRef,
  covered = false,
  swipe,
  children,
}: DetailPageProps) {
  const words = useMessages(messages).artwork;
  const ownMainRef = useRef<HTMLElement>(null);
  const shownRef = mainRef ?? ownMainRef;
  const windowRef = useRef<HTMLDivElement>(null);
  const keyboardSpace = useKeyboardSpace(editing, windowRef);
  usePageKeys(covered ? {} : { Escape: onEscape });

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div
      className="wall-surface detail-page"
      style={keyboardSpace}
      hidden={covered}
    >
      <div ref={windowRef} className="invisible fixed inset-y-0" />
      {formLedge ? (
        <header className="detail-header">
          <div className="wall-ledge form-ledge ledge">{formLedge}</div>
        </header>
      ) : (
        <header className="detail-header">
          <div className="wall-ledge detail-ledge ledge">
            {ledgeTask && <div className="detail-ledge-task">{ledgeTask}</div>}
            <a
              href={wallHref}
              className="button justify-self-start"
              aria-label={words.toWall}
              aria-disabled={saving}
              onClick={(event) => {
                if (isPlainLeftClick(event)) {
                  event.preventDefault();
                  onClose();
                }
              }}
            >
              <svg
                viewBox="0 0 16 16"
                className="size-4"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                aria-hidden="true"
              >
                <path d="M10 2L4 8l6 6" />
              </svg>
              <span className="ledge-back-word">{words.wall}</span>
            </a>
            {navigation}
            <div className="detail-ledge-end">
              {ledgeActions && (
                <div className="detail-ledge-actions">{ledgeActions}</div>
              )}
              {!editing && <RandomLedgeButton random={random} />}
            </div>
          </div>
          {random.problem && !editing ? (
            <RandomNotice
              random={random}
              className="detail-notice"
              onRetry={() => {
                // The notice goes away with the artwork that it is above.
                shownRef.current?.focus();
                random.open();
              }}
            />
          ) : (
            notice
          )}
        </header>
      )}
      <main
        ref={shownRef}
        id="artwork-detail"
        className="detail-main outline-none"
        tabIndex={-1}
        {...swipe}
      >
        {children}
      </main>
    </div>
  );
}
