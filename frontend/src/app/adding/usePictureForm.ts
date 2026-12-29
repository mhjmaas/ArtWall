import { useEffect, useLayoutEffect } from "react";
import { returningWork } from "@/features/adding/known/known";
import type { KeptPicture } from "@/features/adding/leaving/keptPicture";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { resumedFrom, withNamesNow } from "@/features/edit/drafts/drafts";
import {
  draftOf,
  startOfFile,
  startOfReturning,
  type FormStart,
} from "@/features/edit/formStart";
import type { DetailsFormState } from "@/features/edit/useDetailsForm";
import { readForm } from "@/features/edit/drafts/writtenForm";

/** What the form starts with: what is stored of a missing work that comes back, or else
 * what the file tells. */
export function startOfPicture(
  { details, known }: Pick<PictureToAdd, "details" | "known">,
  isCropped: boolean,
): FormStart {
  const returning = returningWork(known, isCropped);
  return returning
    ? startOfReturning(returning.artwork)
    : startOfFile(details);
}

/** Open the form of a picture with what is known of it, and with what the user filled in
 * before the page went away. */
export function usePictureForm(
  picture: PictureToAdd,
  isCropped: boolean,
  kept: KeptPicture | null,
  { form, session, begin, follow, resume }: DetailsFormState,
): void {
  // Before it is drawn, so that the right step shows from the start.
  useLayoutEffect(() => {
    const start = startOfPicture(picture, isCropped);
    begin(start, picture.language);
    const before = readForm(kept?.form);
    if (before) {
      resume(resumedFrom(draftOf(start), before));
    }
  }, []);
  // It can arrive while the user fills in the form already.
  useEffect(
    () => follow(startOfPicture(picture, isCropped)),
    [picture.details, picture.known, isCropped],
  );
  const names = form?.namesLoaded ? form.known : null;
  useEffect(() => {
    const before = readForm(kept?.form);
    if (before && names && session) {
      const { draft, fills, elsewhere, sameArtist } = session;
      resume({
        draft: withNamesNow(draft, before, names),
        fills,
        before: session.before,
        elsewhere,
        sameArtist,
      });
    }
  }, [names !== null]);
}
