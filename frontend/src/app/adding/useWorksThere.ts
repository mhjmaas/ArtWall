import type { WorksAlike } from "@/features/adding/known/AlikeNote";
import { useWorksAlike } from "@/features/adding/known/useWorksAlike";
import type { Leaving } from "@/features/adding/leaving/useLeaving";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import type { DetailsForm } from "@/features/edit/useDetailsForm";
import { hasMore, workInForm } from "@/features/edit/found/valuesOfWork";
import { detailPath } from "@/lib/navigation/routing";
import type { FilterState } from "@/lib/wallState";

interface WorksThereOptions {
  picture: PictureToAdd;
  /** Null until the page knows what it starts with. */
  form: DetailsForm | null;
  filters: FilterState;
  leaving: Leaving;
  /** Open a work that is there already. */
  onOpenWork: (artworkId: string) => void;
}

/** The works on the wall that a picture shows too, with the way to each, and taking over
 * its details. Of several works, only those of one are in the form at a time. */
export function useWorksThere({
  picture,
  form,
  filters,
  leaving,
  onOpenWork,
}: WorksThereOptions): WorksAlike {
  const saving = form?.saving ?? false;
  const { works, wait } = useWorksAlike(picture, saving);
  const usedId = form && workInForm(form.fills);
  return {
    works,
    wait,
    wayTo: ({ id }) =>
      saving
        ? null
        : {
            href: detailPath(id, filters),
            open: () => leaving.requestInstead(() => onOpenWork(id)),
          },
    detailsOf: (work) => {
      const isUsed = usedId === work.id;
      const offers =
        isUsed ||
        (form !== null &&
          usedId === null &&
          hasMore(work, form, form.known));
      return offers
        ? {
            isUsed,
            use: () => form?.takeWork(work),
            undo: () => form?.undoAll({ reference: work.id }),
            saving,
          }
        : null;
    },
  };
}
