import { useId, type Ref } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import type { KindTold, SingleField } from "@/lib/completeArtwork";
import EditField from "@/components/EditField";
import { nameKey } from "@/lib/searchText";
import type { ChosenResult } from "./chosenResult";
import { withName } from "./editRules";
import type { FoundField } from "./foundValues";
import ArtistField from "@/features/edit/fields/ArtistField";
import ElsewhereRow from "@/features/edit/fields/ElsewhereRow";
import FoundRows from "@/features/edit/fields/FoundRows";
import FoundTags from "@/features/edit/fields/FoundTags";
import KindField from "@/features/edit/fields/KindField";
import NamesField from "@/features/edit/fields/NamesField";
import SuggestField from "@/features/edit/fields/SuggestField";
import { kindText, type FolderKind } from "./folderKind";
import { fieldOrigin, namesOrigin } from "./shownOrigins";
import type { DetailsForm } from "./useDetailsForm";

const addTag = (name: string) => `Add tag “${name}”`;
const addCollection = (name: string) => `Add collection “${name}”`;
const addStyle = (name: string) => `Add style “${name}”`;

interface DetailsFieldsProps {
  form: DetailsForm;
  /** Null while the kind goes by the folder alone, which is asked itself. One that the
   * user chose before stays in the form, for when it counts again. */
  folderKind: FolderKind | null;
  kindTold?: KindTold;
  kindRef?: Ref<HTMLDivElement>;
  /** The result that was picked from the lookup. */
  chosen: ChosenResult | null;
}

/** Every field of the form, with where its value came from and what was found for it. */
export default function DetailsFields({
  form,
  folderKind,
  kindTold,
  kindRef,
  chosen,
}: DetailsFieldsProps) {
  const { labels } = useMessages(sharedMessages);
  const toldId = useId();
  const { start, draft, fills, known, saving, review, problems, change } = form;
  const about = (field: SingleField) => {
    const elsewhere = form.elsewhere[field];
    return {
      origin: fieldOrigin(start, field, review.changed.has(field)),
      problem: problems[field],
      found: elsewhere !== undefined && review.changed.has(field) && (
        <ElsewhereRow
          field={field}
          text={
            field === "kind"
              ? kindText(start.values.kind, folderKind)
              : elsewhere
          }
          onUse={() => change({ [field]: elsewhere })}
          saving={saving}
        />
      ),
    };
  };
  const aboutFound = (field: FoundField, narrow = false) => {
    const fill = fills.fields[field];
    const shown = about(field);
    return {
      ...shown,
      origin: fill ? { name: fill.source, hidden: true } : shown.origin,
      found: (
        <>
          {shown.found}
          <FoundRows
            field={field}
            proposal={chosen?.proposals.find((one) => one.field === field)}
            onUse={(proposal) => chosen?.use([proposal])}
            fill={fill}
            litTurn={form.lit?.fields.includes(field) ? form.lit.turn : null}
            onLitUp={form.forgetLit}
            onUndo={() => form.undo(field)}
            narrow={narrow}
            saving={saving}
          />
        </>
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
    <>
      <div className="edit-kind">
        {folderKind && (
          <KindField
            folderKind={folderKind}
            value={draft.kind}
            about={about("kind")}
            told={kindTold}
            toldId={toldId}
            saving={saving}
            ref={kindRef}
            onChange={(kind) => change({ kind })}
          />
        )}
        {kindTold?.words && (
          <p
            id={toldId}
            className={kindTold.wrong ? "edit-problem" : "edit-told"}
            role={kindTold.wrong ? "alert" : undefined}
          >
            {kindTold.words}
          </p>
        )}
      </div>
      <div className="edit-row edit-row-title">
        <EditField label="Title" {...aboutFound("title")}>
          {(control) => (
            <input
              {...control}
              className="edit-input"
              required={!start.titleMayBeEmpty}
              placeholder={start.titleMayBeEmpty ? "No title yet" : undefined}
              autoComplete="off"
              readOnly={saving}
              value={draft.title}
              onChange={(event) => change({ title: event.target.value })}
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
      <div className="edit-row edit-row-artist">
        <EditField label="Artist" {...aboutFound("artist")}>
          {(control) => (
            <ArtistField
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
        <EditField label="Style" {...aboutFound("style")}>
          {(control) => (
            <SuggestField
              {...control}
              className="edit-input select-field"
              placeholder={labels.none.style}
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
        origin={namesOrigin(start, "tags", tags, fills.tags)}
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
        origin={namesOrigin(
          start,
          "collections",
          collections,
          fills.collections,
        )}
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
    </>
  );
}
