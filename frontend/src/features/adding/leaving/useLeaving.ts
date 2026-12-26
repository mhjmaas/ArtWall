import { useEffect } from "react";
import { useUnsavedGuard } from "@/hooks/useUnsavedGuard";
import type { NewWork } from "@/features/adding/useNewWork";

export interface Leaving {
  /** Leave at once when nothing is lost by that, and ask first otherwise. */
  request: () => void;
  /** Do something else that loses the same, under the same question. */
  requestInstead: (action: () => void) => void;
  /** The question, while it is open. */
  question: LeaveAdding | null;
}

export interface LeaveAdding {
  /** What is lost by leaving. */
  words: string;
  stay: () => void;
  leave: () => void;
}

const CROP = "Your crop is not kept.";
const DETAILS = "What you filled in is not kept.";
const ON_ITS_WAY = "It has not arrived yet.";

interface LeavingOptions {
  /** The user chose a crop. */
  cropped: boolean;
  /** The user changed one of the details. */
  filledIn: boolean;
  /** The second step shows. */
  atWork: boolean;
  saving: boolean;
  work: NewWork;
  /** Have the page show, which may wait behind Settings. */
  onAsk: () => void;
  /** Go back to the form, and hear nothing more of the save that waits. */
  onStopSaving: () => void;
  onClose: () => void;
}

/** Ask before the user leaves a picture that they did something with. Once the server
 * saves it, nothing is lost by leaving. */
export function useLeaving({
  cropped,
  filledIn,
  atWork,
  saving,
  work,
  onAsk,
  onStopSaving,
  onClose,
}: LeavingOptions): Leaving {
  const isLost = saving ? work.waits : cropped || filledIn;
  const guard = useUnsavedGuard(isLost, onClose, {
    onAsk: () => {
      // It may arrive while the user reads the question.
      work.hold();
      onAsk();
    },
  });
  const { asking } = guard;
  useEffect(() => {
    if (!asking) {
      work.release();
    }
  }, [asking]);

  // What the step that shows has of it goes first.
  const tellsOfCrop = cropped && !(atWork && filledIn);
  return {
    request: guard.requestLeave,
    requestInstead: guard.requestInstead,
    question: asking
      ? {
          words: saving ? ON_ITS_WAY : tellsOfCrop ? CROP : DETAILS,
          stay: guard.keepEditing,
          leave: () => {
            // Before the page is gone, which takes the browser a moment.
            if (work.stopWaiting()) {
              onStopSaving();
            }
            guard.discard();
          },
        }
      : null,
  };
}
