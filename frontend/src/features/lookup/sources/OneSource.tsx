import { useState } from "react";
import QuestionDialog from "@/components/QuestionDialog";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import AboutSource from "./AboutSource";
import { WIKIPEDIA_ID, type Source } from "./api";
import Fold from "./Fold";
import { messages } from "./messages";
import SourceLimits from "./SourceLimits";
import SourceReading from "./SourceReading";
import SourceTester from "./SourceTester";
import type { SourcesState } from "@/features/lookup/sources/hooks/useSources";
import { WIKIART_ID } from "./wikiArtApi";
import WikiArtKeys from "./WikiArtKeys";

interface OneSourceProps {
  source: Source;
  state: SourcesState;
  /** Ties the form to its Save button, which is not in it. */
  formId: string;
}

/** One source: what it is, a way to try it, and what can be set of it. */
export function OneSource({ source, state, formId }: OneSourceProps) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const { form, notSwitched } = state;
  return (
    <>
      {notSwitched?.source.id === source.id && (
        <p role="alert" className="edit-problem">
          {words.notSwitched(source.name, reasonOf(notSwitched.reason, shared))}
        </p>
      )}
      <AboutSource source={source} />
      {source.id === WIKIART_ID && (
        <WikiArtKeys source={source} onChanged={state.replace} />
      )}
      <SourceTester form={form} />
      <div className="source-folds">
        {!source.built_in && (
          <Fold
            name={words.reading.title}
            open={form.open}
            onOpenChange={form.setOpen}
          >
            <SourceReading id={formId} form={form} />
          </Fold>
        )}
        {/* Wikipedia has no limits of its own, but those of Wikidata. */}
        {source.id !== WIKIPEDIA_ID && (
          <SourceLimits source={source} fields={state.fields} />
        )}
      </div>
      {!source.built_in && <Removal source={source} state={state} />}
    </>
  );
}

/** A new source, which has everything to fill in at once. */
export function NewSource({
  state,
  formId,
}: Omit<OneSourceProps, "source">) {
  const { about } = useMessages(messages);
  return (
    <>
      <p className="source-about">{about.another}</p>
      <SourceReading id={formId} form={state.form} />
      <SourceTester form={state.form} />
    </>
  );
}

function Removal({ source, state }: Omit<OneSourceProps, "formId">) {
  const { own } = useMessages(messages);
  const [asking, setAsking] = useState(false);
  return (
    <>
      <button
        type="button"
        className="text-link source-remove"
        disabled={state.removing}
        onClick={() => setAsking(true)}
      >
        {own.remove}
      </button>
      {state.removeError && (
        <p role="alert" className="edit-problem">
          {state.removeError}
        </p>
      )}
      {asking && (
        <QuestionDialog
          title={own.question.title(source.name)}
          text={own.question.text(source.has_key)}
          keepLabel={own.question.keep}
          onKeep={() => setAsking(false)}
          confirmLabel={own.question.remove}
          onConfirm={() => {
            setAsking(false);
            state.remove(source);
          }}
        />
      )}
    </>
  );
}
