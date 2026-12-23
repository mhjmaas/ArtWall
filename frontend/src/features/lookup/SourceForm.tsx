import { useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import EditField from "@/components/EditField";
import QuestionDialog from "@/components/QuestionDialog";
import {
  DETAILS,
  RIJKSMUSEUM_ID,
  WIKIPEDIA_ID,
  type Source,
  type SourceTextField,
} from "@/features/lookup/sources/api";
import { SIDE_BY_SIDE } from "./layout";
import SourceLimits from "@/features/lookup/sources/SourceLimits";
import SourceTester from "@/features/lookup/sources/SourceTester";
import { WIKIART_ID } from "@/features/lookup/sources/wikiArtApi";
import WikiArtKeys from "@/features/lookup/sources/WikiArtKeys";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import type { SourceForm as SourceFormState } from "@/features/lookup/sources/hooks/useSources";

interface SourceFormProps {
  /** Ties the form to its Save button, which is not in it. */
  id: string;
  form: SourceFormState;
  /** The source changed on the server, besides what is in the form. */
  onChanged: (source: Source) => void;
  onEscape: () => void;
  /** Stays in view at the foot of the card. */
  foot: ReactNode;
}

/** The settings of one source, with a way to try them. */
export default function SourceForm({
  id,
  form,
  onChanged,
  onEscape,
  foot,
}: SourceFormProps) {
  const { source, draft, problems, saving, opened, stops, change } = form;
  const headingId = useId();
  const addressHintId = useId();
  const fieldsHintId = useId();
  const cardRef = useRef<HTMLElement>(null);
  const sideBySide = useMediaQuery(SIDE_BY_SIDE);
  const [removing, setRemoving] = useState(false);

  useLayoutEffect(() => {
    if (opened === 0) {
      return;
    }
    if (!source) {
      cardRef.current?.querySelector("input")?.focus();
    } else if (!sideBySide) {
      cardRef.current?.focus({ preventScroll: true });
      cardRef.current?.scrollIntoView({ block: "start" });
    }
  }, [opened]);

  useLayoutEffect(() => {
    if (stops > 0) {
      cardRef.current
        ?.querySelector<HTMLElement>("[aria-invalid='true']")
        ?.focus();
    }
  }, [stops]);

  const field = (
    name: SourceTextField,
    label: string,
    placeholder: string,
    hintId?: string,
  ) => (
    <EditField key={name} label={label} origin={null} problem={problems[name]}>
      {(control) => (
        <input
          {...control}
          aria-describedby={
            [control["aria-describedby"], hintId].filter(Boolean).join(" ") ||
            undefined
          }
          className="edit-input"
          // Browsers offer saved passwords of the user for a plain one.
          type={name === "key" ? "password" : "text"}
          inputMode={name === "per_minute" || name === "per_hour" ? "numeric" : undefined}
          autoComplete={name === "key" ? "new-password" : "off"}
          autoCapitalize="off"
          spellCheck={false}
          placeholder={placeholder}
          readOnly={saving}
          value={draft[name]}
          onChange={(event) => change({ [name]: event.target.value })}
        />
      )}
    </EditField>
  );
  const hasStoredKey = source?.has_key === true;
  const keepsKey = hasStoredKey && !draft.keyRemoved;

  return (
    <section
      ref={cardRef}
      className="source-card label-card outline-none"
      aria-labelledby={headingId}
      aria-busy={saving}
      tabIndex={-1}
      onKeyDown={(event) => {
        // The page leaves the keys alone in a field.
        if (event.key === "Escape" && !event.defaultPrevented) {
          event.preventDefault();
          onEscape();
        }
      }}
    >
      <div className="source-title">
        <h2 id={headingId}>{source?.name ?? "New source"}</h2>
        {source && !source.built_in && (
          <button
            type="button"
            className="text-link"
            onClick={() => setRemoving(true)}
          >
            Remove
          </button>
        )}
      </div>
      <form
        id={id}
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          form.save();
        }}
      >
        {source?.id === WIKIART_ID ? (
          <>
            <p className="source-built-in">
              Built in and free, but it asks for two keys of your own. Artwall
              reads titles, artists, years, styles, tags and descriptions from
              WikiArt, and keeps a link to the page it used.
            </p>
            <WikiArtKeys source={source} onChanged={onChanged} />
          </>
        ) : source?.id === WIKIPEDIA_ID ? (
          <>
            <p className="source-built-in">
              Built in and free, and mainly there for more accurate
              descriptions. Once a work is found in another source, the Curator
              reads what Wikipedia says about it and writes a short description
              from that, with a link to the article.
            </p>
            <p className="source-built-in">
              Many well-known works have an article, but most others do not. The
              Curator searches Wikipedia for a work itself only when no other
              source has it. Artwall asks Wikipedia no more often than it may
              ask Wikidata.
            </p>
          </>
        ) : source?.id === RIJKSMUSEUM_ID ? (
          <p className="source-built-in">
            Built in and free, so there is nothing to set up. Artwall reads
            titles, artists, years, tags, descriptions and pictures from the
            museum’s own collection, and keeps a link to the page it used. Many
            lesser-known works only have a title and description in Dutch.
          </p>
        ) : source?.built_in ? (
          <p className="source-built-in">
            Built in and free, so there is nothing to set up. Artwall knows how
            to read titles, artists, years, styles and pictures from{" "}
            {source.name}, and keeps a link to the page it used.
          </p>
        ) : (
          <>
            <div className="source-pair">
              {field("name", "Name", "The name of the museum")}
              <div>
                {field(
                  "key",
                  "API key, if it needs one",
                  keepsKey ? "A key is stored" : "No key needed",
                  addressHintId,
                )}
                {hasStoredKey && !draft.key && (
                  <button
                    type="button"
                    className="text-link"
                    onClick={() => change({ keyRemoved: keepsKey, key: "" })}
                  >
                    {keepsKey ? "Remove the stored key" : "Keep the stored key"}
                  </button>
                )}
              </div>
            </div>
            {field(
              "search_address",
              "Search address",
              "https://museum.example/search?q={query}",
              addressHintId,
            )}
            <div className="source-pair">
              {field("results_path", "Results are listed in", "data")}
              {field(
                "details_address",
                "Details address, if separate",
                "Same as search",
                addressHintId,
              )}
            </div>
            <p id={addressHintId} className="edit-note">
              In an address, {"{query}"} stands for the words to search for, {"{id}"}{" "}
              for the ID of a result, and {"{key}"} for the API key. A key without a
              place there is sent as the header X-Api-Key.
            </p>
            <h3>Which of its fields to use</h3>
            <div className="source-fields">
              {DETAILS.map(({ id: detail, name }) =>
                field(detail, name, "Not provided", fieldsHintId),
              )}
            </div>
            <p id={fieldsHintId} className="edit-note">
              A field, a path such as tags[].term, or an address with fields in it,
              such as https://museum.example/{"{image_id}"}.jpg.
            </p>
          </>
        )}
        {/* Closed again for each source, as its other settings are. Wikipedia
            has no limits of its own, but those of Wikidata. */}
        {source?.id !== WIKIPEDIA_ID && (
          <SourceLimits key={source?.id ?? ""} form={form} field={field} />
        )}
      </form>
      <SourceTester form={form} />
      {foot}
      {removing && source && (
        <QuestionDialog
          title={`Remove ${source.name}?`}
          text={
            source.has_key
              ? "Its settings and its key are deleted. Your artworks keep their details."
              : "Its settings are deleted. Your artworks keep their details."
          }
          keepLabel="Keep it"
          onKeep={() => setRemoving(false)}
          confirmLabel="Remove"
          onConfirm={() => {
            setRemoving(false);
            form.remove();
          }}
        />
      )}
    </section>
  );
}
