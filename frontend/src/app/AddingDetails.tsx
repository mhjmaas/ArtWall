import type { ReactNode, Ref } from "react";
import DetailsCard from "@/features/edit/DetailsCard";
import type { ChosenResult } from "@/features/edit/chosenResult";
import {
  AS_ITS_FOLDER,
  asItsFolder,
  CHOOSE_ONE,
  type FolderKind,
} from "@/features/edit/folderKind";
import { searchWords } from "@/features/edit/foundValues";
import type { DetailsForm } from "@/features/edit/useDetailsForm";
import type { NewWork } from "@/features/adding/useNewWork";
import type { FormSlots } from "@/features/adding/WorkPage";
import type { KindTold } from "@/lib/completeArtwork";
import type { Lookup } from "@/features/lookup/useLookup";

function kindOf({ folder, asksHolds, heldKind }: NewWork): FolderKind {
  if (asksHolds) {
    return heldKind
      ? asItsFolder(heldKind, true)
      : { ...AS_ITS_FOLDER, decides: true };
  }
  if (!folder) {
    return AS_ITS_FOLDER;
  }
  return folder.kind ? asItsFolder(folder.kind) : CHOOSE_ONE;
}

interface AddingDetailsProps {
  id: string;
  form: DetailsForm;
  stops: number;
  work: NewWork;
  kindTold: KindTold;
  chosen: ChosenResult | null;
  lookup: Lookup;
  lookupButtonRef: Ref<HTMLButtonElement>;
  slots: FormSlots;
  /** Null when Escape would lose what the user filled in. */
  onEscape: (() => void) | null;
}

/** The form of "Edit details" for a picture that is added, with the lookup. */
export default function AddingDetails({
  id,
  form,
  stops,
  work,
  kindTold,
  chosen,
  lookup,
  lookupButtonRef,
  slots,
  onEscape,
}: AddingDetailsProps): ReactNode {
  return (
    <DetailsCard
      id={id}
      heading="Details"
      note={null}
      form={form}
      folderKind={kindOf(work)}
      kindTold={kindTold}
      kindRef={slots.kindRef}
      stops={stops}
      chosen={chosen}
      lookupOpen={lookup.open}
      onLookup={
        lookup.open ? lookup.close : () => lookup.show(searchWords(form.draft))
      }
      resultsBeside={lookup.open}
      onEscape={() => (lookup.open ? lookup.close() : onEscape?.())}
      lookupButtonRef={lookupButtonRef}
      end={slots.end}
      foot={slots.foot}
    />
  );
}
