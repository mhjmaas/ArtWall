import { useState } from "react";
import PickRow from "@/components/PickRow";
import QuestionDialog from "@/components/QuestionDialog";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import { requestStartOver } from "./api";
import { messages } from "./messages";

/** Empties the catalog, and the settings too when the user chooses that. */
export default function StartOverPanel({ onDone }: { onDone: () => void }) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [settingsToo, setSettingsToo] = useState(false);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<Error | null>(null);

  const startOver = async () => {
    setAsking(false);
    setFailure(null);
    setBusy(true);
    try {
      await requestStartOver(settingsToo);
    } catch (reason: unknown) {
      setFailure(asError(reason));
      setBusy(false);
      return;
    }
    // It stays busy, because the page is about to load anew.
    onDone();
  };

  const settings = <li>{words.settings}</li>;
  const question = settingsToo
    ? words.question.settingsToo
    : words.question.catalog;
  return (
    <div className="start-over">
      <PickRow
        name={words.settingsToo}
        detail={words.noCopy}
        checked={settingsToo}
        onChange={setSettingsToo}
      />
      <div className="start-over-columns">
        <section>
          <h3>{words.goes.title}</h3>
          <ul>
            <li>{words.goes.filledIn}</li>
            <li>{words.goes.curator}</li>
            <li>{words.goes.folders}</li>
            <li>{words.goes.lists}</li>
            {settingsToo && settings}
          </ul>
        </section>
        <section>
          <h3>{words.stays.title}</h3>
          <ul>
            <li>{words.stays.pictures}</li>
            <li>{words.stays.thumbnails}</li>
            <li>{words.stays.catalog}</li>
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
          {busy ? words.starting : words.start}
        </button>
        <p>{words.forEverybody}</p>
      </div>
      {failure && (
        <p role="alert" className="edit-problem">
          {reasonOf(failure, shared)}
        </p>
      )}
      {asking && (
        <QuestionDialog
          title={question.title}
          text={question.text}
          keepLabel={words.keep}
          onKeep={() => setAsking(false)}
          confirmLabel={words.start}
          onConfirm={() => void startOver()}
        />
      )}
    </div>
  );
}
