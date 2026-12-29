import { useEffect, useRef, useState } from "react";
import QuestionDialog from "@/components/QuestionDialog";
import { messages } from "@/features/wall/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import { removeMissing, type Missing } from "@/lib/scanApi";

const countOf = ({ works, copies }: Missing) => works + copies;

interface MissingWorksProps {
  missing: Missing;
  /** Artwall cannot be reached. */
  disconnected: boolean;
  /** Nothing is missing any more, and what had the focus is gone with it. */
  onGone: () => void;
}

/** Tells how many works and copies are missing, and removes them for good once the
 * user agrees. Shows nothing while none are. */
export default function MissingWorks({
  missing,
  disconnected,
  onGone,
}: MissingWorksProps) {
  const words = useMessages(messages).missing;
  const sharedWords = useMessages(sharedMessages);
  // The numbers that the question tells, which stay while more go missing.
  const [asked, setAsked] = useState<Missing | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Error | null>(null);
  const shownRef = useRef(false);
  const unavailable = busy || disconnected;
  const count = countOf(missing);

  useEffect(() => {
    if (count === 0 && shownRef.current) {
      setAsked(null);
      setProblem(null);
      if (document.activeElement === document.body) {
        onGone();
      }
    }
    shownRef.current = count > 0;
  }, [count, onGone]);

  const remove = async (told: Missing) => {
    setAsked(null);
    setProblem(null);
    setBusy(true);
    try {
      await removeMissing(told);
    } catch (reason: unknown) {
      setProblem(asError(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {count > 0 && (
        <div className="menu-missing">
          <p>{words.told(missing)}</p>
          <button
            type="button"
            className="text-link"
            aria-busy={busy}
            aria-disabled={unavailable || undefined}
            onClick={() => {
              if (!unavailable) {
                setAsked(missing);
              }
            }}
          >
            {busy ? words.removing : words.remove}
          </button>
          {problem && (
            <p role="alert" className="menu-missing-problem">
              {reasonOf(problem, sharedWords)}
            </p>
          )}
        </div>
      )}
      {asked !== null && count > 0 && (
        <QuestionDialog
          title={words.question(asked)}
          text={words.warning(asked)}
          keepLabel={words.keep(countOf(asked))}
          onKeep={() => setAsked(null)}
          confirmLabel={words.remove}
          onConfirm={() => void remove(asked)}
        />
      )}
    </>
  );
}
