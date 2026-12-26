import type { ReactNode, Ref } from "react";
import DetailsCard from "@/features/edit/DetailsCard";
import type { ChosenResult } from "@/features/edit/chosenResult";
import {
  AS_ITS_FOLDER,
  asBefore,
  asItsFolder,
  CHOOSE_ONE,
  type FolderKind,
} from "@/features/edit/folderKind";
import { searchWords } from "@/features/edit/foundValues";
import type { DetailsForm } from "@/features/edit/useDetailsForm";
import type { NewWork } from "@/features/adding/useNewWork";
import AlikeNote, {
  type WorksAlike,
} from "@/features/adding/known/AlikeNote";
import KnownNote from "@/features/adding/known/KnownNote";
import { hangs, type KnownPicture } from "@/features/adding/known/known";
import { useSteadyField } from "@/features/adding/known/useSteadyField";
import type { FormSlots } from "@/features/adding/WorkPage";
import type { KindTold } from "@/lib/completeArtwork";
import type { Lookup } from "@/features/lookup/useLookup";

function kindOf({
  folder,
  asksHolds,
  heldKind,
  returning,
  earlierKind,
}: NewWork): FolderKind {
  if (earlierKind) {
    return asBefore(earlierKind);
  }
  if (asksHolds) {
    return heldKind
      ? asItsFolder(heldKind, !returning)
      : { ...AS_ITS_FOLDER, decides: !returning };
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
  known: KnownPicture | null;
  isCropped: boolean;
  alike: WorksAlike;
  chosen: ChosenResult | null;
  lookup: Lookup;
  lookupButtonRef: Ref<HTMLButtonElement>;
  slots: FormSlots;
  /** Null while Escape does nothing. */
  onEscape: (() => void) | null;
}

/** The form of "Edit details" for a picture that is added, with the lookup. */
export default function AddingDetails({
  id,
  form,
  stops,
  work,
  kindTold,
  known,
  isCropped,
  alike,
  chosen,
  lookup,
  lookupButtonRef,
  slots,
  onEscape,
}: AddingDetailsProps): ReactNode {
  // The answer can come while the user types, and the form follows it.
  useSteadyField(known, form.start, alike.works, alike.wait);
  const same = hangs(known) ? known.artwork : null;
  return (
    <DetailsCard
      id={id}
      heading="Details"
      note={null}
      first={
        <>
          <KnownNote
            known={known}
            isCropped={isCropped}
            way={same && alike.wayTo(same)}
            details={same && isCropped ? alike.detailsOf(same) : null}
          />
          <AlikeNote {...alike} />
        </>
      }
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
