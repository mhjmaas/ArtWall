import { useState } from "react";
import QuestionDialog from "@/components/QuestionDialog";
import AboutSource from "./AboutSource";
import { WIKIPEDIA_ID, type Source } from "./api";
import Fold from "./Fold";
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
  const { form } = state;
  return (
    <>
      {state.errorId === source.id && (
        <p role="alert" className="edit-problem">
          {state.error}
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
            name="How Artwall reads it"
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
  return (
    <>
      <p className="source-about">
        Any public API works, without code. Tell Artwall where to search, and
        which fields hold the title, the artist and so on.
      </p>
      <SourceReading id={formId} form={state.form} />
      <SourceTester form={state.form} />
    </>
  );
}

function Removal({ source, state }: Omit<OneSourceProps, "formId">) {
  const [asking, setAsking] = useState(false);
  return (
    <>
      <button
        type="button"
        className="text-link source-remove"
        disabled={state.removing}
        onClick={() => setAsking(true)}
      >
        Remove this source
      </button>
      {state.removeError && (
        <p role="alert" className="edit-problem">
          {state.removeError}
        </p>
      )}
      {asking && (
        <QuestionDialog
          title={`Remove ${source.name}?`}
          text={
            source.has_key
              ? "Its settings and its key are deleted. Your artworks keep their details."
              : "Its settings are deleted. Your artworks keep their details."
          }
          keepLabel="Keep it"
          onKeep={() => setAsking(false)}
          confirmLabel="Remove"
          onConfirm={() => {
            setAsking(false);
            state.remove(source);
          }}
        />
      )}
    </>
  );
}
