import { useQueue } from "@/features/curator/useQueue";
import TriedWorks from "@/features/curating/TriedWorks";

interface FirstSetupTriedProps {
  /** The works that the Curator tried. */
  ids: string[];
  /** Starting is on its way. */
  busy: boolean;
  onContinue: () => void;
  onChange: () => void;
}

/** The works that the Curator tried first, as it curates them, and the ways on. */
export default function FirstSetupTried({
  ids,
  busy,
  onContinue,
  onChange,
}: FirstSetupTriedProps) {
  const { status } = useQueue();
  // The art that is still to curate.
  const more = status?.more;
  return (
    <TriedWorks ids={ids} finished={status?.done ?? 0}>
      <button
        type="button"
        className="button button-filled"
        disabled={more === undefined || busy}
        onClick={onContinue}
      >
        {more ? `Continue with all ${more.toLocaleString("en")} works` : "Continue"}
      </button>
      <button type="button" className="button" onClick={onChange}>
        Change the setup
      </button>
    </TriedWorks>
  );
}
