import { useState } from "react";
import PickRow from "@/components/PickRow";
import QuestionDialog from "@/components/QuestionDialog";
import { reasonOf } from "@/lib/requestErrors";
import { requestStartOver } from "./api";

const LOST = {
  catalog:
    "What you filled in, your favorites and what the Curator found go, for everybody who uses this Artwall. The Curator has to look at all your art again, which can take long. Your settings and keys stay.",
  settingsToo:
    "What you filled in, your favorites, what the Curator found, and your settings and keys go, for everybody who uses this Artwall. You connect the model and your Frames again, and the Curator has to look at all your art again, which can take long.",
};

/** Empties the catalog, and the settings too when the user chooses that. */
export default function StartOverPanel({ onDone }: { onDone: () => void }) {
  const [settingsToo, setSettingsToo] = useState(false);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const startOver = async () => {
    setAsking(false);
    setProblem(null);
    setBusy(true);
    try {
      await requestStartOver(settingsToo);
    } catch (reason: unknown) {
      setProblem(reasonOf(reason));
      setBusy(false);
      return;
    }
    // It stays busy, because the page is about to load anew.
    onDone();
  };

  // Among what goes or what stays, as the user chooses.
  const settings = (
    <li>
      Your settings and keys: the Curator’s model, the metadata sources, your
      contact address and your Frames
    </li>
  );
  return (
    <div className="start-over">
      <PickRow
        name="Also remove settings and keys"
        detail="No copy of these is kept."
        checked={settingsToo}
        onChange={setSettingsToo}
      />
      <div className="start-over-columns">
        <section>
          <h3>What goes</h3>
          <ul>
            <li>Everything you filled in, and your favorites</li>
            <li>Everything the Curator found, and its log</li>
            <li>
              What you marked your folders as, and whether file names are read
            </li>
            <li>Your styles, tags, collections and saved searches</li>
            {settingsToo && settings}
          </ul>
        </section>
        <section>
          <h3>What stays</h3>
          <ul>
            <li>Your pictures stay in place when you start over</li>
            <li>The small copies of them, so your wall is back sooner</li>
            <li>
              One copy of the old catalog, in Artwall’s data folder, in place of
              an earlier one
            </li>
            {!settingsToo && settings}
          </ul>
        </section>
      </div>
      <div className="start-over-end">
        <button
          type="button"
          className="button"
          aria-busy={busy}
          aria-disabled={busy || undefined}
          onClick={() => {
            if (!busy) {
              setAsking(true);
            }
          }}
        >
          {busy ? "Starting over…" : "Start over"}
        </button>
        <p>This is for everybody who uses this Artwall.</p>
      </div>
      {problem && (
        <p role="alert" className="edit-problem">
          {problem}
        </p>
      )}
      {asking && (
        <QuestionDialog
          title={
            settingsToo
              ? "Remove the catalog, settings and keys?"
              : "Start over with an empty catalog?"
          }
          text={settingsToo ? LOST.settingsToo : LOST.catalog}
          keepLabel="Keep everything"
          onKeep={() => setAsking(false)}
          confirmLabel="Start over"
          onConfirm={() => void startOver()}
        />
      )}
    </div>
  );
}
