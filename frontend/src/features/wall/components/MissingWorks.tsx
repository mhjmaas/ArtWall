import { useEffect, useRef, useState } from "react";
import QuestionDialog from "@/components/QuestionDialog";
import { reasonOf } from "@/lib/api";
import { removeMissingWorks } from "@/lib/scanApi";
import { worksLabel } from "@/lib/wallState";

interface MissingWorksProps {
  count: number;
  /** Artwall cannot be reached. */
  disconnected: boolean;
  /** None are missing any more, and what had the focus is gone with them. */
  onGone: () => void;
}

/** Tells how many works are missing, and removes them for good once the user agrees.
 * Shows nothing while none are. */
export default function MissingWorks({
  count,
  disconnected,
  onGone,
}: MissingWorksProps) {
  // The number that the question tells, which stays while more go missing.
  const [asked, setAsked] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const shownRef = useRef(false);
  const unavailable = busy || disconnected;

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

  const remove = async (told: number) => {
    setAsked(null);
    setProblem(null);
    setBusy(true);
    try {
      await removeMissingWorks(told);
    } catch (reason: unknown) {
      setProblem(reasonOf(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {count > 0 && (
        <>
          <p className="menu-remark">
            {worksLabel(count)} {count === 1 ? "is" : "are"} missing. Artwall keeps
            what it knows about {count === 1 ? "it" : "them"} for when{" "}
            {count === 1 ? "it is" : "they are"} back.
          </p>
          <button
            type="button"
            className="text-link"
            aria-busy={busy}
            aria-disabled={unavailable || undefined}
            onClick={() => {
              if (!unavailable) {
                setAsked(count);
              }
            }}
          >
            {busy ? "Removing…" : "Remove for good"}
          </button>
          {problem && (
            <p role="alert" className="menu-note">
              {problem}
            </p>
          )}
        </>
      )}
      {asked !== null && count > 0 && (
        <QuestionDialog
          title={`Remove ${asked.toLocaleString("en")} missing ${asked === 1 ? "work" : "works"} for good?`}
          text={`What you filled in, your favorites and what the Curator found for ${
            asked === 1 ? "this missing work" : "these missing works"
          } go, for everybody who uses this Artwall. This cannot be undone. If a drive is not connected, connect it instead.`}
          keepLabel={asked === 1 ? "Keep it" : "Keep them"}
          onKeep={() => setAsked(null)}
          confirmLabel="Remove for good"
          onConfirm={() => void remove(asked)}
        />
      )}
    </>
  );
}
