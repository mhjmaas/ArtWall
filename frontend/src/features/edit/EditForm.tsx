import { useId, useLayoutEffect, useRef, type Ref } from "react";
import type { ChosenResult } from "./chosenResult";
import { KINDS, type Kind, type SingleField } from "@/lib/completeArtwork";
import EditField from "@/components/EditField";
import { fieldOrigin, namesOrigin, withName } from "./editRules";
import FillBox from "./FillBox";
import FoundRows from "./FoundRows";
import FoundTags from "./FoundTags";
import type { FoundField } from "./foundValues";
import { SearchIcon } from "@/components/icons";
import { nameKey } from "@/lib/searchText";
import NamesField from "./NamesField";
import SuggestField from "./SuggestField";
import type { EditForm as EditFormState } from "./useEditing";

const addTag = (name: string) => `Add tag “${name}”`;
const addCollection = (name: string) => `Add collection “${name}”`;
const addStyle = (name: string) => `Add style “${name}”`;

interface EditFormProps {
  /** Ties the form to its Save button on the ledge. */
  id: string;
  form: EditFormState;
  /** Counts how often saving was held up by a field that is not right. */
  stops: number;
  /** The result that was picked from the lookup. */
  chosen: ChosenResult | null;
  lookupOpen: boolean;
  onLookup: () => void;
  /** The results hang beside the form, with what can be done with the one picked. */
  resultsBeside: boolean;
  onEscape: () => void;
  lookupButtonRef: Ref<HTMLButtonElement>;
  ref?: Ref<HTMLElement>;
}

function kindName(kind: Kind): string {
  return KINDS.find(({ id }) => id === kind)?.name ?? kind;
}

/** Takes the label's place to change what is stored about the artwork. */
export default function EditForm({
  id,
  form,
  stops,
  chosen,
  lookupOpen,
  onLookup,
  resultsBeside,
  onEscape,
  lookupButtonRef,
  ref,
}: EditFormProps) {
  const headingId = useId();
  const formRef = useRef<HTMLFormElement>(null);
  const { original, draft, fills, known, saving, review, problems, change } =
    form;

  // The form may come back after the lookup, which is no new problem.
  const shownStopsRef = useRef(stops);
  useLayoutEffect(() => {
    if (stops !== shownStopsRef.current) {
      shownStopsRef.current = stops;
      formRef.current
        ?.querySelector<HTMLElement>("[aria-invalid='true']")
        ?.focus();
    }
  }, [stops]);

  const about = (field: SingleField) => ({
    origin: fieldOrigin(original, field, review.changed.has(field)),
    problem: problems[field],
  });
  const aboutFound = (field: FoundField, narrow = false) => {
    const fill = fills.fields[field];
    const shown = about(field);
    return {
      ...shown,
      origin: fill ? { name: fill.source, hidden: true } : shown.origin,
      found: (
        <FoundRows
          field={field}
          proposal={chosen?.proposals.find((one) => one.field === field)}
          onUse={(proposal) => chosen?.use([proposal])}
          fill={fill}
          onUndo={() => form.undo(field)}
          narrow={narrow}
          saving={saving}
        />
      ),
    };
  };
  const tags = withName(draft.tags, draft.newTag, known.tags);
  const collections = withName(
    draft.collections,
    draft.newCollection,
    known.collections,
  );

  return (
    <section
      ref={ref}
      className="edit-form label-card outline-none"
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
      <div className="lookup-head">
        <h1 id={headingId}>Edit details</h1>
        <button
          ref={lookupButtonRef}
          type="button"
          className="button"
          onClick={onLookup}
        >
          <SearchIcon className="size-4.5" />
          {lookupOpen ? "Close lookup" : chosen ? "Look again" : "Look it up"}
        </button>
      </div>
      {chosen && !resultsBeside && <FillBox chosen={chosen} />}
      <form
        ref={formRef}
        id={id}
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          form.save();
        }}
      >
        <EditField label="Title" {...aboutFound("title")}>
          {(control) => (
            <input
              {...control}
              className="edit-input"
              required
              autoComplete="off"
              readOnly={saving}
              value={draft.title}
              onChange={(event) => change({ title: event.target.value })}
            />
          )}
        </EditField>
        <div className="edit-row edit-row-year">
          <EditField label="Artist" {...aboutFound("artist")}>
            {(control) => (
              <SuggestField
                {...control}
                className="edit-input"
                placeholder="Unknown"
                autoCapitalize="words"
                readOnly={saving}
                value={draft.artist}
                names={known.artists}
                onChange={(artist) => change({ artist })}
              />
            )}
          </EditField>
          <EditField label="Year" {...aboutFound("year", true)}>
            {(control) => (
              <input
                {...control}
                className="edit-input"
                inputMode="numeric"
                placeholder="Unknown"
                autoComplete="off"
                readOnly={saving}
                value={draft.year}
                onChange={(event) => change({ year: event.target.value })}
              />
            )}
          </EditField>
        </div>
        <div className="edit-row edit-row-kind">
          <EditField label="Style" {...aboutFound("style")}>
            {(control) => (
              <SuggestField
                {...control}
                className="edit-input select-field"
                placeholder="No style yet"
                autoCapitalize="words"
                closed
                addLabel={addStyle}
                readOnly={saving}
                value={draft.style}
                names={known.styles}
                onChange={(style) => change({ style })}
                onChoose={(style) => {
                  const listed = known.styles.find(
                    (one) => nameKey(one) === nameKey(style),
                  );
                  if (listed) {
                    change({ style: listed });
                  } else {
                    form.addStyle(style);
                  }
                }}
              />
            )}
          </EditField>
          <EditField
            label="Kind"
            {...about("kind")}
            origin={draft.kind ? about("kind").origin : null}
          >
            {(control) => (
              <select
                {...control}
                className="edit-input select-field"
                value={draft.kind}
                aria-disabled={saving}
                onChange={({ target }) => {
                  const chosen = KINDS.find(({ id }) => id === target.value);
                  change({ kind: chosen?.id ?? "" });
                }}
              >
                <option value="">
                  {kindName(original.folder_kind)}, as its folder
                </option>
                {KINDS.map((kind) => (
                  <option key={kind.id} value={kind.id}>
                    {kind.name}
                  </option>
                ))}
              </select>
            )}
          </EditField>
        </div>
        <EditField label="Description" {...aboutFound("description")}>
          {(control) => (
            <textarea
              {...control}
              className="edit-input"
              rows={chosen && !draft.description ? 2 : 4}
              placeholder="What is worth knowing about this picture?"
              readOnly={saving}
              value={draft.description}
              onChange={(event) => change({ description: event.target.value })}
            />
          )}
        </EditField>
        <NamesField
          label="Tags"
          origin={namesOrigin(original, "tags", tags, fills.tags)}
          problem={problems.tags}
          names={draft.tags}
          typed={draft.newTag}
          known={known.tags}
          placeholder="Add a tag"
          addLabel={addTag}
          removeLabel={(name) => `Remove tag ${name}`}
          readOnly={saving}
          onChange={(names, newTag) => change({ tags: names, newTag })}
          found={
            chosen && (
              <FoundTags
                key={chosen.result.reference}
                tags={chosen.tags}
                saving={saving}
                onAdd={chosen.addTag}
              />
            )
          }
        />
        <NamesField
          label="Collections"
          origin={namesOrigin(original, "collections", collections)}
          problem={problems.collections}
          names={draft.collections}
          typed={draft.newCollection}
          known={known.collections}
          placeholder="Add to a collection"
          addLabel={addCollection}
          removeLabel={(name) => `Remove from ${name}`}
          readOnly={saving}
          onChange={(names, newCollection) =>
            change({ collections: names, newCollection })
          }
        />
      </form>
      {form.namesError && (
        <p className="edit-note">
          Existing names cannot be suggested at the moment.{" "}
          <button type="button" className="text-link" onClick={form.retryNames}>
            Try again
          </button>
        </p>
      )}
      <p className="edit-note">
        Saved in Artwall only. Your picture file never changes.
      </p>
    </section>
  );
}
