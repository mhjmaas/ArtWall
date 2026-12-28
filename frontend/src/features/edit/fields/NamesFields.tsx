import { useMessages } from "@/hooks/useMessages";
import { withTypedName } from "@/features/edit/editRules";
import type { ChosenResult } from "@/features/edit/found/chosenResult";
import { messages } from "@/features/edit/messages";
import { namesOrigin } from "@/features/edit/shownOrigins";
import type { DetailsForm } from "@/features/edit/useDetailsForm";
import FoundTags from "./FoundTags";
import NamesField from "./NamesField";

interface NamesFieldsProps {
  form: DetailsForm;
  /** The result that was picked from the lookup. */
  chosen: ChosenResult | null;
}

/** The tags and the collections, with the tags that were found. */
export default function NamesFields({ form, chosen }: NamesFieldsProps) {
  const words = useMessages(messages);
  const { start, draft, fills, known, saving, problems, change } = form;
  const tags = withTypedName(draft.tags, draft.newTag, known.tags);
  const collections = withTypedName(
    draft.collections,
    draft.newCollection,
    known.collections,
  );

  return (
    <>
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
