import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import type { WayOut } from "@/features/adding/AddingLedge";
import AddingPage from "@/features/adding/AddingPage";
import { useCrop } from "@/features/adding/crop/useCrop";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { returningWork } from "@/features/adding/known/known";
import { kindWords } from "@/features/adding/kindWords";
import { messages as addingMessages } from "@/features/adding/language/messages";
import type { AddedPicture } from "@/features/adding/savingApi";
import GoOnQuestion from "@/features/adding/leaving/GoOnQuestion";
import LeaveAddingQuestion from "@/features/adding/leaving/LeaveAddingQuestion";
import { useKeeping } from "@/features/adding/leaving/useKeeping";
import { useLeaving } from "@/features/adding/leaving/useLeaving";
import { useNewWork } from "@/features/adding/useNewWork";
import type {
  ChosenPicture,
  PictureOffer,
} from "@/features/adding/usePictureToAdd";
import WorkPage from "@/features/adding/WorkPage";
import { useStoredModel } from "@/features/curator/useStoredModel";
import { useBehindSettings } from "@/features/detail/useBehindSettings";
import {
  moveForAdded,
  moveForLookup,
  moveForStep,
} from "@/features/detail/editMove";
import { chosenResult } from "@/features/edit/chosenResult";
import { resumedFrom } from "@/features/edit/drafts";
import FillBox from "@/features/edit/FillBox";
import {
  draftOf,
  startOfFile,
  startOfReturning,
  type FormStart,
} from "@/features/edit/formStart";
import { useDetailsForm } from "@/features/edit/useDetailsForm";
import { readForm, writtenForm } from "@/features/edit/writtenForm";
import LookupPanel from "@/features/lookup/LookupPanel";
import { useChosenNote } from "@/features/lookup/useChosenNote";
import { useLookup } from "@/features/lookup/useLookup";
import type { Sender } from "@/features/sending/api";
import { useSender } from "@/features/sending/useSender";
import { UNKNOWN_WIDTH } from "@/features/sending/useSending";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import { usePanelFocus } from "@/hooks/usePanelFocus";
import type { FilterState } from "@/lib/wallState";
import AddingDetails from "./AddingDetails";
import { useWorksThere } from "./useWorksThere";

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

/** What the form starts with: what is stored of a missing work that comes back, or else
 * what the file tells. */
function startOfPicture(
  { details, known }: Pick<PictureToAdd, "details" | "known">,
  isCropped: boolean,
): FormStart {
  const returning = returningWork(known, isCropped);
  return returning
    ? startOfReturning(returning.artwork)
    : startOfFile(details);
}

interface AddingScreenProps {
  picture: PictureToAdd;
  chosen: ChosenPicture;
  /** The question whether to go on with a picture from before. */
  offer: PictureOffer | null;
  frames: Frames;
  filters: FilterState;
  /** The snapshot of the wall, to load the names to choose from again for another. */
  snapshot: number | null;
  wayOut: WayOut;
  /** Settings is open over the page. */
  covered: boolean;
  sourcesHref: string;
  onOpenSources: () => void;
  onAdded: (added: AddedPicture) => void;
  /** Open a work that is there already. */
  onOpenWork: (artworkId: string) => void;
  /** Come back into view from behind Settings. */
  onUncover: () => void;
  onClose: () => void;
}

/** Adding a picture in two steps: how it looks on the favorite Frame, with the mat that
 * it would start with there, and then its details and where it goes. */
export default function AddingScreen({
  picture,
  chosen,
  offer,
  frames,
  filters,
  snapshot,
  wayOut,
  covered,
  sourcesHref,
  onOpenSources,
  onAdded,
  onOpenWork,
  onUncover,
  onClose,
}: AddingScreenProps) {
  const words = useMessages(addingMessages);
  const { sender } = useSender(
    frames.favorite?.id ?? null,
    undefined,
    frames.household !== null,
  );
  const { model } = useStoredModel();
  const { selectedFolders } = filters;
  const openRef = useRef(true);
  useEffect(() => {
    openRef.current = true;
    return () => {
      openRef.current = false;
    };
  }, []);
  const { form, session, stops, begin, follow, resume, stopSaving } =
    useDetailsForm<AddedPicture>({
      open: true,
      snapshot,
      savesUnchanged: true,
      save: (_, from) =>
        work.save((received) => {
          const start = startOfPicture(received, isCropped);
          const { changes, found } = from(start);
          return { changes, found };
        }),
      onSaved: (added, stillOpen) => {
        if (!stillOpen) {
          return;
        }
        if (covered || wayOut.to === "first-setup") {
          onAdded(added);
          return;
        }
        moveForAdded(isCropped, () => {
          // The change waits a frame, and the page may have been left first.
          if (openRef.current) {
            onAdded(added);
          }
        });
      },
      onFailed: (error) => work.failed(error),
    });
  const ownKind = form?.draft.kind || null;
  const saving = form?.saving ?? false;
  const { kept } = chosen;
  const cropping = useCrop(picture, kept?.crop ?? null);
  // Known before the picture shows.
  const isCropped = cropping.toKeep.isOn;
  const work = useNewWork({
    picture,
    crop: cropping.parts,
    chosen,
    kept,
    wallFolder: selectedFolders.length === 1 ? selectedFolders[0] : null,
    ownKind,
    saving,
  });
  // Before it is drawn, so that the right step shows from the start.
  useLayoutEffect(() => {
    const start = startOfPicture(picture, isCropped);
    begin(start);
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

  const [onWork, setOnWork] = useState(kept?.atWork ?? false);
  // Artwall may only refuse the file once the user went on.
  const atWork = onWork && picture.problem?.about !== "file";
  const savingRef = useRef(saving);
  savingRef.current = saving;
  const leaving = useLeaving({
    cropped: offer === null && cropping.toKeep.isOn,
    filledIn: offer === null && (form?.review.changed.size ?? 0) > 0,
    atWork,
    saving,
    work,
    onAsk: onUncover,
    onStopSaving: stopSaving,
    onClose,
  });
  useKeeping(
    picture,
    {
      atWork: onWork,
      crop: cropping.toKeep,
      folder: work.folderToKeep,
      holds: work.holds,
      // What the picture tells may have come after the form opened.
      form:
        session &&
        writtenForm({ ...session, before: draftOf(session.start) }),
    },
    { asks: offer !== null, saving },
  );
  const question = offer ? (
    <GoOnQuestion {...offer} />
  ) : (
    leaving.question && <LeaveAddingQuestion {...leaving.question} />
  );
  const alike = useWorksThere({ picture, form, filters, leaving, onOpenWork });
  const lookup = useLookup(atWork, covered, (open, change) => {
    // Nobody would see it move behind Settings.
    if (covered) {
      change();
    } else {
      moveForLookup(open, change);
    }
  });
  const chosenNote = useChosenNote(lookup);
  const focus = usePanelFocus(atWork && lookup.open, { startAtTop: true });
  const rememberPlace = useBehindSettings(covered);
  const formId = useId();
  const screen = startingScreen(sender);
  if (!form) {
    return null;
  }
  if (!atWork) {
    const chooseAnother = (file: File) => {
      setOnWork(false);
      chosen.choose(file);
    };
    return (
      <div hidden={covered}>
        <AddingPage
          covered={covered}
          picture={picture}
          cropping={cropping}
          screen={screen}
          wayOut={wayOut}
          onChoose={chooseAnother}
          onDrop={
            covered || offer
              ? null
              : (file) => {
                  if (picture.problem?.about === "file") {
                    // There is no picture to lose, and what was filled in stays.
                    chooseAnother(file);
                  } else {
                    leaving.requestInstead(() => chosen.replace(file));
                  }
                }
          }
          onTryAgain={chosen.tryAgain}
          alike={alike}
          onNext={() => moveForStep(() => setOnWork(true))}
          onClose={leaving.request}
          question={question}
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
    lookup.chosen && chosenResult(form, lookup.chosen, chosenNote);
  // What is being saved is not left by a key that was meant for something else.
  const onEscape = saving ? null : leaving.request;
  return (
    <div hidden={covered}>
      <WorkPage
        picture={picture}
        cropping={cropping}
        screen={screen}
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
                  kindTold={kindWords(
                    work,
                    ownKind,
                    model?.connected ?? false,
                    words,
                  )}
                  known={picture.known}
                  isCropped={isCropped}
                  alike={alike}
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
        wayOut={wayOut}
        move={moveForStep}
        onBack={() =>
          moveForStep(() => {
            // The change waits a frame, and saving may have started first.
            if (!savingRef.current) {
              setOnWork(false);
            }
          })
        }
        onKeepEditing={() => {
          if (work.stopWaiting()) {
            stopSaving();
          }
        }}
        onClose={leaving.request}
        onEscape={onEscape}
        question={question}
      />
    </div>
  );
}
