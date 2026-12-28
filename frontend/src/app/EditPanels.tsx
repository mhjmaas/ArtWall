import type { ReactNode, Ref } from "react";
import { chosenResult } from "@/features/edit/found/chosenResult";
import DetailsCard from "@/features/edit/DetailsCard";
import FillBox from "@/features/edit/found/FillBox";
import { asItsFolder } from "@/features/edit/folderKind";
import { searchWords } from "@/features/edit/found/searchWords";
import LookupPanel from "@/features/lookup/LookupPanel";
import type { EditForm } from "@/features/edit/useEditing";
import { useChosenNote } from "@/features/lookup/useChosenNote";
import type { Lookup } from "@/features/lookup/useLookup";
import { useMessages } from "@/hooks/useMessages";
import { usePanelFocus } from "@/hooks/usePanelFocus";
import { messages } from "./language/messages";

interface EditPanelsProps {
  formId: string;
  form: EditForm;
  stops: number;
  formRef: Ref<HTMLElement>;
  lookup: Lookup;
  /** Stays in view at the foot of the form. */
  foot: ReactNode;
  sourcesHref: string;
  onOpenSources: () => void;
}

/** The form with the lookup beside it, or in its place where there is no room. */
export default function EditPanels({
  formId,
  form,
  stops,
  formRef,
  lookup,
  foot,
  sourcesHref,
  onOpenSources,
}: EditPanelsProps) {
  const words = useMessages(messages).editing;
  const { open, beside } = lookup;
  const chosenNote = useChosenNote(lookup);
  const focus = usePanelFocus(open, { startAtTop: true });
  const chosen = lookup.chosen && chosenResult(form, lookup.chosen, chosenNote);
  return (
    <>
      {(!open || beside) && (
        <DetailsCard
          ref={formRef}
          id={formId}
          heading={words.title}
          note={words.note}
          form={form}
          folderKind={asItsFolder(form.original.folder_kind)}
          stops={stops}
          chosen={chosen}
          lookupOpen={open}
          onLookup={
            open ? lookup.close : () => lookup.show(searchWords(form.draft))
          }
          resultsBeside={open}
          onEscape={open ? lookup.close : form.guard.requestLeave}
          lookupButtonRef={focus.sideButtonRef}
          foot={foot}
        />
      )}
      {open && (
        <LookupPanel
          ref={focus.panelRef}
          lookup={lookup}
          sourcesHref={sourcesHref}
          // What is being saved must not be left.
          onOpenSources={form.saving ? null : onOpenSources}
          foot={beside && chosen && <FillBox chosen={chosen} besideForm />}
        />
      )}
    </>
  );
}
