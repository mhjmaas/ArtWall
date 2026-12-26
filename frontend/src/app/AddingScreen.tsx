import { useEffect, useId, useState } from "react";
import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import AddingPage from "@/features/adding/AddingPage";
import { useCrop } from "@/features/adding/crop/useCrop";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { kindWords } from "@/features/adding/kindWords";
import type { AddedPicture } from "@/features/adding/savingApi";
import { useNewWork } from "@/features/adding/useNewWork";
import type { ChosenPicture } from "@/features/adding/usePictureToAdd";
import WorkPage from "@/features/adding/WorkPage";
import { useStoredModel } from "@/features/curator/useStoredModel";
import { useBehindSettings } from "@/features/detail/useBehindSettings";
import { moveForLookup } from "@/features/detail/editMove";
import { chosenResult } from "@/features/edit/chosenResult";
import FillBox from "@/features/edit/FillBox";
import { startOfFile } from "@/features/edit/formStart";
import { useDetailsForm } from "@/features/edit/useDetailsForm";
import LookupPanel from "@/features/lookup/LookupPanel";
import { useLookup } from "@/features/lookup/useLookup";
import type { Sender } from "@/features/sending/api";
import { useSender } from "@/features/sending/useSender";
import { UNKNOWN_WIDTH } from "@/features/sending/useSending";
import type { Frames } from "@/hooks/useFrames";
import { usePanelFocus } from "@/hooks/usePanelFocus";
import { wallPath } from "@/lib/navigation/routing";
import type { FilterState } from "@/lib/wallState";
import AddingDetails from "./AddingDetails";

/** Shadowbox in Polar, as long as no Frame has told its mats. The server has it in
 * backend/src/artwall/sending/mock.py. */
const USUAL_MAT: ScreenView = { matWidth: 11, color: "#eeeeea" };

/** How a Frame shows a picture that does not fit it, as the send panel starts. */
function startingScreen(sender: Sender | null): ScreenView {
  if (!sender || sender.mats_status === "unknown") {
    return USUAL_MAT;
  }
  const { start_mat: mat, mat_types: types, mat_colors: colors } = sender;
  const type = types.find(({ id }) => id === mat?.type);
  const color = colors.find(({ id }) => id === mat?.color);
  return type && color
    ? { matWidth: type.width_percent ?? UNKNOWN_WIDTH, color: color.value }
    : BARE_SCREEN;
}

interface AddingScreenProps {
  picture: PictureToAdd;
  chosen: ChosenPicture;
  frames: Frames;
  filters: FilterState;
  /** The snapshot of the wall, to load the names to choose from again for another. */
  snapshot: number | null;
  /** Settings is open over the page. */
  covered: boolean;
  sourcesHref: string;
  onOpenSources: () => void;
  onAdded: (added: AddedPicture) => void;
  onClose: () => void;
}

/** Adding a picture in two steps: how it looks on the favorite Frame, with the mat that
 * it would start with there, and then its details and where it goes. */
export default function AddingScreen({
  picture,
  chosen,
  frames,
  filters,
  snapshot,
  covered,
  sourcesHref,
  onOpenSources,
  onAdded,
  onClose,
}: AddingScreenProps) {
  const { sender } = useSender(
    frames.favorite?.id ?? null,
    undefined,
    frames.household !== null,
  );
  const { model } = useStoredModel();
  const { selectedFolders } = filters;
  const { form, stops, begin, follow, stopSaving } = useDetailsForm<AddedPicture>({
    open: true,
    snapshot,
    savesUnchanged: true,
    save: (_, from) =>
      work.save((told) => {
        const { changes, found } = from(startOfFile(told));
        return { changes, found };
      }),
    onSaved: (added, stillOpen) => {
      if (stillOpen) {
        onAdded(added);
      }
    },
    problemOf: (error) => {
      work.failed(error);
      return null;
    },
  });
  const ownKind = form?.draft.kind || null;
  const saving = form?.saving ?? false;
  const cropping = useCrop(picture);
  const work = useNewWork({
    picture,
    crop: cropping.parts,
    chosen,
    wallFolder: selectedFolders.length === 1 ? selectedFolders[0] : null,
    ownKind,
    saving,
  });
  useEffect(() => begin(startOfFile(null)), []);
  // It can arrive while the user fills in the form already.
  useEffect(() => follow(startOfFile(picture.details)), [picture.details]);

  const [onWork, setOnWork] = useState(false);
  // Artwall may only refuse the file once the user went on.
  const atWork = onWork && picture.problem?.about !== "file";
  const lookup = useLookup(atWork, covered, (open, change) => {
    // Nobody would see it move behind Settings.
    if (covered) {
      change();
    } else {
      moveForLookup(open, change);
    }
  });
  const focus = usePanelFocus(atWork && lookup.open, { startAtTop: true });
  const rememberPlace = useBehindSettings(covered);
  const formId = useId();
  const wallHref = wallPath(filters);
  if (!atWork || !form) {
    return (
      <div hidden={covered}>
        <AddingPage
          covered={covered}
          picture={picture}
          cropping={cropping}
          screen={startingScreen(sender)}
          wallHref={wallHref}
          onChoose={(file) => {
            setOnWork(false);
            chosen.choose(file);
          }}
          onTryAgain={chosen.tryAgain}
          onNext={() => setOnWork(true)}
          onClose={onClose}
        />
      </div>
    );
  }

  const checked = {
    ...form,
    // A field that is not right goes first, as it does in the form.
    save: () => {
      const isRight = Object.keys(form.review.problems).length === 0;
      if (!saving && !(isRight && work.isHeldUp())) {
        form.save();
      }
    },
  };
  const result =
    lookup.chosen && chosenResult(form, lookup.chosen, lookup.chosenNote);
  const onEscape = form.review.changed.size === 0 && !saving ? onClose : null;
  return (
    <div hidden={covered}>
      <WorkPage
        picture={picture}
        cropping={cropping}
        work={work}
        typed={form.draft}
        saving={saving}
        formId={formId}
        form={
          lookup.open && !lookup.beside
            ? null
            : (slots) => (
                <AddingDetails
                  id={formId}
                  form={checked}
                  stops={stops}
                  work={work}
                  kindTold={kindWords(work, ownKind, model?.connected ?? false)}
                  chosen={result}
                  lookup={lookup}
                  lookupButtonRef={focus.sideButtonRef}
                  slots={slots}
                  onEscape={onEscape}
                />
              )
        }
        lookup={
          lookup.open
            ? {
                close: lookup.close,
                panel: (
                  <LookupPanel
                    ref={focus.panelRef}
                    lookup={lookup}
                    sourcesHref={sourcesHref}
                    // What is being saved must not be left.
                    onOpenSources={
                      saving
                        ? null
                        : () => {
                            rememberPlace();
                            onOpenSources();
                          }
                    }
                    foot={
                      lookup.beside &&
                      result && <FillBox chosen={result} besideForm />
                    }
                  />
                ),
              }
            : null
        }
        covered={covered}
        wallHref={wallHref}
        onBack={() => setOnWork(false)}
        onKeepEditing={() => {
          if (work.stopWaiting()) {
            stopSaving();
          }
        }}
        onClose={onClose}
        onEscape={onEscape}
      />
    </div>
  );
}
