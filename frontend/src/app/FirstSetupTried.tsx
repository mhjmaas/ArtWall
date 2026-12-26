import Logo from "@/components/Logo";
import { useQueue } from "@/features/curator/useQueue";
import TryingWorks from "@/features/curator/TryingWorks";
import TriedWorks from "@/features/curating/TriedWorks";
import { useTriedWorks } from "@/features/curating/useTriedWorks";
import FirstSetupPage from "@/features/first-setup/FirstSetupPage";
import { triedWords, tryingWords } from "@/features/first-setup/stepWords";
import type { Side } from "@/lib/motion";
import { useMediaQuery } from "@/hooks/useMediaQuery";

interface FirstSetupTriedProps {
  /** The works that the Curator tries. */
  ids: string[];
  /** The side that it comes from. Null when nothing is to move. */
  from: Side | null;
  /** Starting is on its way. */
  busy: boolean;
  /** Why the last change did not work. */
  problem: string | null;
  onContinue: () => void;
  onChange: () => void;
}

/** The Curator as it tries a few works, what came of them once it is done, and the
 * ways on. */
export default function FirstSetupTried({
  ids,
  from,
  busy,
  problem,
  onContinue,
  onChange,
}: FirstSetupTriedProps) {
  const { status, problem: queueProblem, ask } = useQueue();
  const tried = useTriedWorks(ids, status?.done ?? 0);
  // As in first-setup.css, where the words stand beside the panel.
  const wide = useMediaQuery("(width >= 64rem)");
  const { works } = tried;
  const waiting = works?.some((work) => work.curation_status === "waiting");
  if (!works || (waiting && !status)) {
    return (
      <div className="wall-surface first-setup">
        <Logo place="corner" />
      </div>
    );
  }
  // The art that is still to curate.
  const more = status?.more;
  const goOn = more ? `Continue with all ${more.toLocaleString("en-GB")} works` : "Continue";
  const cannotGoOn = more === undefined || busy;

  if (waiting && status) {
    const links = (
      <div className="first-setup-links">
        {more ? (
          <button
            type="button"
            className="text-link"
            disabled={cannotGoOn}
            onClick={onContinue}
          >
            {goOn}
          </button>
        ) : null}
        <button type="button" className="text-link" onClick={onChange}>
          Change the setup
        </button>
      </div>
    );
    return (
      <FirstSetupPage
        shown="trying"
        from={from}
        ownLabels
        number={null}
        words={tryingWords(works.length, Boolean(more))}
        problem={problem ?? queueProblem}
        ways={wide && links}
      >
        <div className="first-setup-stack">
          <TryingWorks works={works} status={status} onAsk={ask} />
          {!wide && links}
        </div>
      </FirstSetupPage>
    );
  }
  return (
    <FirstSetupPage
      shown="tried"
      from={from}
      number={null}
      words={triedWords(works.length, Boolean(more))}
      problem={problem}
    >
      <TriedWorks works={works} problem={tried.problem}>
        <button
          type="button"
          className="button button-filled"
          disabled={cannotGoOn}
          onClick={onContinue}
        >
          {goOn}
        </button>
        <button type="button" className="button" onClick={onChange}>
          Change the setup
        </button>
      </TriedWorks>
    </FirstSetupPage>
  );
}
