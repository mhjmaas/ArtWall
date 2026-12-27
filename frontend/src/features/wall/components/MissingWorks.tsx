import { useEffect, useRef, useState } from "react";
import QuestionDialog from "@/components/QuestionDialog";
import { reasonOf } from "@/lib/requestErrors";
import { removeMissing, type Missing } from "@/lib/scanApi";
import { counted, worksLabel } from "@/lib/wallState";

const countOf = ({ works, copies }: Missing) => works + copies;

/** Say what is missing, as in "2 works and 1 copy of another work are missing." */
function missingLine(missing: Missing): string {
  const { works, copies } = missing;
  const ofWorks = works
    ? counted(copies, "copy of another work", "copies of other works")
    : counted(copies, "copy of a work", "copies of works");
  const parts = [works && worksLabel(works), copies && ofWorks].filter(Boolean);
  const verb = countOf(missing) === 1 ? "is" : "are";
  return `${parts.join(" and ")} ${verb} missing.`;
}

function question({ works, copies }: Missing): { title: string; text: string } {
  const what = [
    works && counted(works, "missing work", "missing works"),
    copies && counted(copies, "missing copy", "missing copies"),
  ].filter(Boolean);
  const lost =
    works > 0 &&
    `What you filled in, your favorites and what the Curator found for ${
      works === 1 ? "this missing work" : "these missing works"
    } go, for everybody who uses this Artwall.`;
  const stays =
    copies > 0 &&
    (copies === 1
      ? "The work of the missing copy stays, without the mark of that folder."
      : "The works of the missing copies stay, without the marks of those folders.");
  return {
    title: `Remove ${what.join(" and ")} for good?`,
    text: [
      lost,
      stays,
      "This cannot be undone. If a drive is not connected, connect it instead.",
    ]
      .filter(Boolean)
      .join(" "),
  };
}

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
  // The numbers that the question tells, which stay while more go missing.
  const [asked, setAsked] = useState<Missing | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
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
      setProblem(reasonOf(reason));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {count > 0 && (
        <div className="menu-missing">
          <p>
            {missingLine(missing)} Artwall keeps what it knows about{" "}
            {count === 1 ? "it" : "them"} for when{" "}
            {count === 1 ? "it is" : "they are"} back.
          </p>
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
            {busy ? "Removing…" : "Remove for good"}
          </button>
          {problem && (
            <p role="alert" className="menu-missing-problem">
              {problem}
            </p>
          )}
        </div>
      )}
      {asked !== null && count > 0 && (
        <QuestionDialog
          {...question(asked)}
          keepLabel={countOf(asked) === 1 ? "Keep it" : "Keep them"}
          onKeep={() => setAsked(null)}
          confirmLabel="Remove for good"
          onConfirm={() => void remove(asked)}
        />
      )}
    </>
  );
}
