import type { Ref } from "react";
import { chosenResult } from "@/features/edit/chosenResult";
import EditForm from "@/features/edit/EditForm";
import FillBox from "@/features/edit/FillBox";
import { searchWords } from "@/features/edit/foundValues";
import LookupPanel from "@/features/lookup/LookupPanel";
import type { EditForm as EditFormState } from "@/features/edit/useEditing";
import type { Lookup } from "@/features/lookup/useLookup";
import { usePanelFocus } from "@/hooks/usePanelFocus";

interface EditPanelsProps {
  formId: string;
  form: EditFormState;
  stops: number;
  formRef: Ref<HTMLElement>;
  lookup: Lookup;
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
  sourcesHref,
  onOpenSources,
}: EditPanelsProps) {
  const { open, beside } = lookup;
  const focus = usePanelFocus(open, { startAtTop: true });
  const chosen = lookup.chosen && chosenResult(form, lookup.chosen, lookup.chosenNote);
  return (
    <>
      {(!open || beside) && (
        <EditForm
          ref={formRef}
          id={formId}
          form={form}
          stops={stops}
          chosen={chosen}
          lookupOpen={open}
          onLookup={
            open ? lookup.close : () => lookup.show(searchWords(form.draft))
          }
          resultsBeside={open}
          onEscape={open ? lookup.close : form.guard.requestLeave}
          lookupButtonRef={focus.sideButtonRef}
        />
      )}
      {open && (
        <LookupPanel
          ref={focus.panelRef}
          lookup={lookup}
          sourcesHref={sourcesHref}
          // What is being saved must not be left.
          onOpenSources={form.saving ? null : onOpenSources}
          foot={beside && chosen && <FillBox chosen={chosen} />}
        />
      )}
    </>
  );
}
