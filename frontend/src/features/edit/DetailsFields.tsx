import { useId, useState, type Ref } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import type { KindTold, SingleField } from "@/lib/completeArtwork";
import EditField from "@/components/EditField";
import type { ChosenResult } from "@/features/edit/found/chosenResult";
import { listedName, withTypedName } from "./editRules";
import type { FoundField } from "@/features/edit/found/foundValues";
import ArtistField from "@/features/edit/fields/ArtistField";
import ElsewhereRow from "@/features/edit/fields/ElsewhereRow";
import FoundRows from "@/features/edit/fields/FoundRows";
import FoundTags from "@/features/edit/fields/FoundTags";
import KindField from "@/features/edit/fields/KindField";
import SameArtistLine from "@/features/edit/fields/SameArtistLine";
import NamesField from "@/features/edit/fields/NamesField";
import SuggestField from "@/features/edit/fields/SuggestField";
import { mayLackTitle } from "./formStart";
import { kindText, type FolderKind } from "./folderKind";
import { messages } from "./messages";
import { fieldOrigin, namesOrigin } from "./shownOrigins";
import { languageOf, languagesThatStay } from "./textLanguages";
import type { DetailsForm } from "./useDetailsForm";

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
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const toldId = useId();
  const { language: page } = useLanguage();
  const langOf = useLangOf();
  const emptiedId = useId();
  const sameArtistId = useId();
  const [typesArtist, setTypesArtist] = useState(false);
  const { start, draft, fills, known, saving, review, problems, change } = form;
  const nextTitle = start.texts.title.next;
  const stays = draft.description.trim()
    ? []
    : languagesThatStay(start.texts.description, form.language);
  const about = (field: SingleField) => {
    const elsewhere = form.elsewhere[field];
    return {
      origin: fieldOrigin(form, field, page, words),
      problem: problems[field],
      found: elsewhere !== undefined && review.changed.has(field) && (
        <ElsewhereRow
          field={field}
          text={
            field === "kind"
              ? kindText(start.values.kind, folderKind, words, shared)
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
      origin: fill
        ? { name: words.origin(fill.origin), hidden: true }
        : shown.origin,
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
  const tags = withTypedName(draft.tags, draft.newTag, known.tags);
  const collections = withTypedName(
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
        <EditField label={words.fields.title} {...aboutFound("title")}>
          {(control) => (
            <input
              {...control}
              className="edit-input"
              lang={langOf(
                draft.title ? languageOf(form, "title") : nextTitle?.language,
              )}
              required={!mayLackTitle(start)}
              placeholder={
                nextTitle?.text ??
                (start.titleMayBeEmpty ? words.empty.title : undefined)
              }
              autoComplete="off"
              readOnly={saving}
              value={draft.title}
              onChange={(event) => change({ title: event.target.value })}
            />
          )}
        </EditField>
        <EditField label={words.fields.year} {...aboutFound("year", true)}>
          {(control) => (
            <input
              {...control}
              className="edit-input"
              inputMode="numeric"
              placeholder={words.empty.year}
              autoComplete="off"
              readOnly={saving}
              value={draft.year}
              onChange={(event) => change({ year: event.target.value })}
            />
          )}
        </EditField>
      </div>
      <div className="edit-row edit-row-artist">
        <EditField
          label={words.fields.artist}
          {...aboutFound("artist")}
          noteId={sameArtistId}
        >
          {(control) => (
            <ArtistField
              {...control}
              className="edit-input"
              placeholder={words.empty.artist}
              autoCapitalize="words"
              readOnly={saving}
              value={draft.artist}
              known={known.artists}
              onChange={(artist) => {
                setTypesArtist(true);
                change({ artist });
              }}
              onLeave={() => setTypesArtist(false)}
            />
          )}
        </EditField>
        <SameArtistLine id={sameArtistId} form={form} typing={typesArtist} />
        <EditField label={words.fields.style} {...aboutFound("style")}>
          {(control) => (
            <SuggestField
              {...control}
              className="edit-input select-field"
              placeholder={shared.labels.none.style}
              autoCapitalize="words"
              closed
              addLabel={words.addStyle}
              readOnly={saving}
              value={draft.style}
              known={known.styles}
              onChange={(style) => change({ style })}
              onChoose={(style) => {
                const listed = listedName(style, known.styles);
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
      <EditField
        label={words.fields.description}
        {...aboutFound("description")}
        noteId={stays.length > 0 ? emptiedId : undefined}
      >
        {(control) => (
          <textarea
            {...control}
            className="edit-input"
            lang={
              draft.description
                ? langOf(languageOf(form, "description"))
                : undefined
            }
            rows={chosen && !draft.description ? 2 : 4}
            placeholder={words.empty.description}
            readOnly={saving}
            value={draft.description}
            onChange={(event) => change({ description: event.target.value })}
          />
        )}
      </EditField>
      <div id={emptiedId} role="status">
        {stays.length > 0 && (
          <p className="edit-told">
            {shared.forms.emptied(form.language, stays)}
          </p>
        )}
      </div>
      <NamesField
        label={words.fields.tags}
        origin={namesOrigin(start, "tags", tags, fills.tags, words)}
        problem={problems.tags}
        names={draft.tags}
        typed={draft.newTag}
        known={known.tags}
        placeholder={words.empty.tags}
        addLabel={words.addTag}
        removeLabel={words.removeTag}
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
        label={words.fields.collections}
        origin={namesOrigin(
          start,
          "collections",
          collections,
          fills.collections,
          words,
        )}
        problem={problems.collections}
        names={draft.collections}
        typed={draft.newCollection}
        known={known.collections}
        placeholder={words.empty.collections}
        addLabel={words.addCollection}
        removeLabel={words.removeCollection}
        readOnly={saving}
        onChange={(names, newCollection) =>
          change({ collections: names, newCollection })
        }
      />
    </>
  );
}
