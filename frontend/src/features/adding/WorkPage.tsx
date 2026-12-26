import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
  type RefObject,
} from "react";
import CardFoot from "@/components/CardFoot";
import FramedPicture, { pictureRatio } from "@/components/FramedPicture";
import { useKeyboardSpace } from "@/hooks/useKeyboardSpace";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { usePageKeys } from "@/lib/keyboard";
import AddingLedge from "./AddingLedge";
import FileDestination from "./FileDestination";
import { croppedStyle } from "@/features/adding/crop/pictureStyle";
import type { Cropping } from "@/features/adding/crop/useCrop";
import FolderPicker from "@/features/adding/folders/FolderPicker";
import type { PictureToAdd } from "./pictureToAdd";
import type { FolderToChoose, TypedName } from "./savingApi";
import { BESIDE, BLACK_FINISH } from "./steps";
import type { NewWork } from "./useNewWork";

/** What the page has for the form with the details, which is not its own. */
export interface FormSlots {
  kindRef: RefObject<HTMLSelectElement | null>;
  /** Where the file goes, in smaller windows. */
  end: ReactNode;
  foot: ReactNode;
}

interface WorkPageProps {
  picture: PictureToAdd;
  cropping: Cropping;
  work: NewWork;
  /** What the file is named after. */
  typed: TypedName;
  saving: boolean;
  /** Ties the button that adds the picture to the form. */
  formId: string;
  /** The form with the details. Null while the lookup has its place. */
  form: ((slots: FormSlots) => ReactNode) | null;
  /** The lookup, while it is open. */
  lookup: { panel: ReactNode; close: () => void } | null;
  /** Another page is open over this one, which waits as it is. */
  covered: boolean;
  wallHref: string;
  /** Back to the picture. */
  onBack: () => void;
  onClose: () => void;
  /** Null when Escape would lose what the user filled in. */
  onEscape: (() => void) | null;
}

/** The second step of adding a picture: what it is, and where it goes. */
export default function WorkPage({
  picture,
  cropping,
  work,
  typed,
  saving,
  formId,
  form,
  lookup,
  covered,
  wallHref,
  onBack,
  onClose,
  onEscape,
}: WorkPageProps) {
  const beside = useMediaQuery(BESIDE);
  // The folder that is chosen in the list, while that takes the place of the form.
  const [picking, setPicking] = useState<{
    chosen: FolderToChoose | null;
  } | null>(null);
  // Where the form comes from. Beside or after the lookup, it has a move of its own.
  const [from, setFrom] = useState<"right" | "left" | undefined>("right");
  const isLookingUp = lookup !== null;
  useEffect(() => {
    if (isLookingUp) {
      setFrom(undefined);
    }
  }, [isLookingUp]);
  const windowRef = useRef<HTMLDivElement>(null);
  const keyboardSpace = useKeyboardSpace(!beside, windowRef);
  const mainRef = useRef<HTMLElement>(null);
  const folderRef = useRef<HTMLButtonElement>(null);
  const kindRef = useRef<HTMLSelectElement>(null);
  const { shown, problem: notSent } = picture;
  const { folder, missing, problem, stops } = work;
  const { isOn: isCropped, size, crop, saved } = cropping;
  const shape = {
    width: shown?.width ?? null,
    height: shown?.height ?? null,
    ...(isCropped && saved),
    orientation: null,
  };

  useEffect(() => mainRef.current?.focus({ preventScroll: true }), []);
  useLayoutEffect(() => {
    if (stops === 0) {
      return;
    }
    let wrong: HTMLElement | null = null;
    if (missing === "kind" || problem?.about === "kind") {
      wrong = kindRef.current;
    } else if (missing === "folder" || problem?.about === "folder") {
      wrong = folderRef.current;
    }
    wrong?.focus();
    // With the words under it.
    const about = wrong?.closest(".edit-kind") ?? wrong?.parentElement;
    about?.scrollIntoView({ block: "nearest" });
  }, [stops]);

  const wasPickingRef = useRef(false);
  useLayoutEffect(() => {
    if (wasPickingRef.current && !picking) {
      folderRef.current?.focus();
    }
    wasPickingRef.current = picking !== null;
  }, [picking]);
  const stopPicking = () => {
    setFrom("left");
    setPicking(null);
  };
  const escape = picking ? stopPicking : (lookup?.close ?? onEscape);
  usePageKeys(covered || !escape ? {} : { Escape: escape });

  const failed = problem !== null || notSent !== null;
  // Each has a key, because the ledge shows one in the place of another. A press on what
  // is the same button to React would also do what that becomes, and keep the focus.
  const back = (
    <button
      key="back"
      type="button"
      className="button"
      aria-disabled={saving}
      onClick={() => {
        if (!saving) {
          onBack();
        }
      }}
    >
      Back
    </button>
  );
  const add = (
    <button
      key="add"
      type="submit"
      form={formId}
      className="button button-filled"
      aria-disabled={saving}
      aria-busy={saving}
    >
      {saving ? "Saving…" : failed ? "Try again" : "Add picture"}
    </button>
  );
  const notAdded = failed && !saving && (
    <p className="adding-not-added">
      {problem?.unanswered && !notSent ? "No answer yet." : "Not added yet."}
    </p>
  );
  const cancel = (
    <button key="cancel" type="button" className="button" onClick={stopPicking}>
      {beside ? "Cancel" : "Back"}
    </button>
  );
  const use = (
    <button
      key="use"
      type="button"
      className="button button-filled"
      aria-disabled={!picking?.chosen}
      onClick={() => {
        if (picking?.chosen) {
          work.chooseFolder(picking.chosen);
          stopPicking();
        }
      }}
    >
      Use this folder
    </button>
  );
  const toForm = lookup && (
    <button
      key="to-form"
      type="button"
      className="button"
      onClick={lookup.close}
    >
      Back
    </button>
  );
  const step = <p className="adding-step">Step 2 of 2</p>;
  const footOf = (parts: ReactNode) => beside && <CardFoot>{parts}</CardFoot>;

  const destination = (
    <FileDestination
      picture={picture}
      crop={isCropped ? saved : null}
      work={work}
      typed={typed}
      saving={saving}
      folderRef={folderRef}
      picking={picking !== null}
      onPick={() => setPicking({ chosen: folder })}
      onAskKind={beside ? null : () => kindRef.current?.focus()}
    />
  );
  return (
    <div className="wall-surface adding-page" style={keyboardSpace}>
      <div ref={windowRef} className="invisible fixed inset-y-0" />
      <AddingLedge
        wall={beside ? { href: wallHref, onOpen: onClose } : null}
        back={picking ? cancel : form ? back : toForm}
        wayOn={picking ? use : form && add}
      >
        {beside ? step : !picking && ((form && notAdded) || step)}
      </AddingLedge>
      <main
        ref={mainRef}
        className="adding-work outline-none"
        tabIndex={-1}
        aria-busy={saving}
        data-from={from}
      >
        <div className="adding-side" style={pictureRatio(shape)}>
          <div className="adding-hung" data-cropped={isCropped || undefined}>
            <FramedPicture
              className="adding-picture"
              artwork={{ sha256: BLACK_FINISH, ...shape }}
              state={shown ? "loaded" : "loading"}
              image={
                shown
                  ? {
                      src: shown.src,
                      alt: "Your picture",
                      draggable: false,
                      style: isCropped ? croppedStyle(size, crop) : undefined,
                    }
                  : { alt: "" }
              }
            />
          </div>
          {beside && (
            <section
              className="adding-destination label-card"
              aria-label="The file"
            >
              {destination}
            </section>
          )}
        </div>
        {picking ? (
          <FolderPicker
            list={work.list}
            chosen={picking.chosen}
            onChoose={(chosen) => setPicking({ chosen })}
            onCancel={stopPicking}
            foot={footOf(
              <>
                {cancel}
                {use}
              </>,
            )}
          />
        ) : (
          form?.({
            kindRef,
            end: !beside && (
              <div className="adding-destination">{destination}</div>
            ),
            foot: footOf(
              <>
                {notAdded}
                {back}
                {add}
              </>,
            ),
          })
        )}
        {lookup?.panel}
      </main>
    </div>
  );
}
