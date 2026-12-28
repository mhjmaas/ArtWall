import {
  useEffect,
  useLayoutEffect,
  useRef,
  type ReactNode,
  type RefObject,
} from "react";
import CardFoot from "@/components/CardFoot";
import FramedPicture, {
  BARE_SCREEN,
  type ScreenView,
} from "@/components/FramedPicture";
import { useKeyboardSpace } from "@/hooks/useKeyboardSpace";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useMessages } from "@/hooks/useMessages";
import { usePageKeys } from "@/lib/keyboard";
import { sharedMessages } from "@/lib/language/messages";
import AddingLedge, { type WayOut } from "./AddingLedge";
import { croppedStyle } from "@/features/adding/crop/pictureStyle";
import type { Cropping } from "@/features/adding/crop/useCrop";
import FolderField from "@/features/adding/folders/FolderField";
import FolderPicker from "@/features/adding/folders/FolderPicker";
import { usePickingFolder } from "@/features/adding/folders/usePickingFolder";
import { messages as folderMessages } from "@/features/adding/folders/messages";
import { messages } from "./language/messages";
import type { PictureToAdd } from "./pictureToAdd";
import SavedAs from "./SavedAs";
import type { TypedName } from "./savingApi";
import SendingBar from "@/features/adding/sending/SendingBar";
import SendingWords from "@/features/adding/sending/SendingWords";
import { BESIDE, BLACK_FINISH, wholeScreen } from "./steps";
import type { NewWork } from "./useNewWork";

/** What the page has for the form with the details, which is not its own. */
export interface FormSlots {
  kindRef: RefObject<HTMLDivElement | null>;
  /** Where the picture goes, which often tells its kind. */
  place: ReactNode;
  /** What the file will be called. */
  end: ReactNode;
  foot: ReactNode;
}

interface WorkPageProps {
  picture: PictureToAdd;
  cropping: Cropping;
  /** How the favorite Frame shows a work that does not fit it. */
  screen: ScreenView;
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
  wayOut: WayOut;
  /** Does a change of the card, maybe a moment later. */
  move: (change: () => void) => void;
  /** Back to the picture. */
  onBack: () => void;
  /** Back to the form while the picture is still being sent, which goes on. */
  onKeepEditing: () => void;
  /** Leave, or ask first. */
  onClose: () => void;
  /** Null while Escape does nothing. */
  onEscape: (() => void) | null;
  /** What the page asks, if anything. */
  question: ReactNode;
}

/** The second step of adding a picture: what it is, and where it goes. */
export default function WorkPage({
  picture,
  cropping,
  screen,
  work,
  typed,
  saving,
  formId,
  form,
  lookup,
  covered,
  wayOut,
  move,
  onBack,
  onKeepEditing,
  onClose,
  onEscape,
  question,
}: WorkPageProps) {
  const { forms, tryAgain } = useMessages(sharedMessages);
  const words = useMessages(messages);
  const { use: useFolder } = useMessages(folderMessages);
  const beside = useMediaQuery(BESIDE);
  const isNarrow = useMediaQuery("(width < 22.5rem)");
  const windowRef = useRef<HTMLDivElement>(null);
  const keyboardSpace = useKeyboardSpace(!beside, windowRef);
  const mainRef = useRef<HTMLElement>(null);
  const folderRef = useRef<HTMLButtonElement>(null);
  const holdsRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLDivElement>(null);
  const kindRef = useRef<HTMLDivElement>(null);
  const addRef = useRef<HTMLButtonElement>(null);
  const picking = usePickingFolder(work.chooseFolder, move);
  const { shown, problem: notSent } = picture;
  const { folder, missing, problem, stops } = work;
  // One that is gone is not in the list any more.
  const isListed = work.list.folders?.some(({ path }) => path === folder?.path);
  // Once it has arrived, saving goes on by itself and cannot be stopped.
  const waits = saving && picture.id === null;
  const { isOn: isCropped, size, crop, saved } = cropping;
  // A crop fills the Frame, as it does in the first step.
  const shape = isCropped || !shown ? { width: 16, height: 9 } : shown;

  useEffect(() => mainRef.current?.focus({ preventScroll: true }), []);
  useLayoutEffect(() => {
    if (stops === 0) {
      return;
    }
    let wrong: HTMLElement | null = null;
    if (missing === "holds") {
      wrong = holdsRef.current?.querySelector("button") ?? null;
    } else if (missing === "kind" || problem?.about === "kind") {
      wrong = kindRef.current?.querySelector("button") ?? null;
    } else if (missing === "folder" || problem?.about === "folder") {
      wrong = folderRef.current;
    } else if (problem || notSent) {
      wrong = fileRef.current;
    }
    wrong?.focus();
    // With the words under it.
    const about =
      wrong === fileRef.current
        ? wrong
        : (wrong?.closest(".edit-kind, .folder-holds") ?? wrong?.parentElement);
    about?.scrollIntoView({ block: "nearest" });
  }, [stops]);

  const waitedRef = useRef(waits);
  useLayoutEffect(() => {
    // "Keep editing" went away with the focus on it.
    if (waitedRef.current && !waits && document.activeElement === document.body) {
      addRef.current?.focus({ preventScroll: true });
    }
    waitedRef.current = waits;
  }, [waits]);

  const wasPickingRef = useRef(false);
  useLayoutEffect(() => {
    if (wasPickingRef.current && !picking.isOpen) {
      folderRef.current?.focus();
    }
    wasPickingRef.current = picking.isOpen;
  }, [picking.isOpen]);
  const escape = picking.isOpen ? picking.close : (lookup?.close ?? onEscape);
  usePageKeys(covered || !escape ? {} : { Escape: escape });

  const failed = problem !== null || notSent !== null;
  // Each has a key, because the ledge shows one in the place of another. A press on what
  // is the same button to React would also do what that becomes, and keep the focus.
  const back = waits ? (
    <button
      key="keep-editing"
      type="button"
      className="button"
      aria-label={words.keepEditing}
      onClick={onKeepEditing}
    >
      {isNarrow ? words.edit : words.keepEditing}
    </button>
  ) : (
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
      {words.back}
    </button>
  );
  const add = (
    <button
      key="add"
      ref={addRef}
      type="submit"
      form={formId}
      className="button button-filled"
      aria-disabled={saving}
      aria-busy={saving}
    >
      {saving ? forms.saving : failed ? tryAgain : words.add}
    </button>
  );
  const notAdded = failed && !saving && (
    <p className="adding-not-added">
      {problem?.what === "no-answer" ? words.noAnswerYet : words.notAdded}
    </p>
  );
  const progress = <SendingWords picture={picture} waits={waits} />;
  const bar = waits && <SendingBar sent={picture.sent} className="on-edge" />;
  const cancel = (
    <button key="cancel" type="button" className="button" onClick={picking.close}>
      {beside ? forms.cancel : words.back}
    </button>
  );
  const use = (
    <button
      key="use"
      type="button"
      className="button button-filled"
      aria-disabled={!picking.canUse}
      onClick={picking.use}
    >
      {useFolder}
    </button>
  );
  const toForm = lookup && (
    <button
      key="to-form"
      type="button"
      className="button"
      onClick={lookup.close}
    >
      {words.back}
    </button>
  );
  const step = <p className="adding-step">{words.step(2)}</p>;
  const footOf = (parts: ReactNode) =>
    beside && (
      <CardFoot>
        {parts}
        {question}
      </CardFoot>
    );

  // Only the picture can go wrong by itself, while nobody waits for it.
  const afterPress = notSent === null || saving || work.waitedInVain;
  const place = (
    <FolderField
      work={work}
      saving={saving}
      afterPress={afterPress}
      buttonRef={folderRef}
      holdsRef={holdsRef}
      onPick={() => {
        if (problem?.about === "folder") {
          // Its drive may be back.
          work.list.reload();
        }
        picking.open(isListed ? folder : null);
      }}
    />
  );
  return (
    <div className="wall-surface adding-page" style={keyboardSpace}>
      <div ref={windowRef} className="invisible fixed inset-y-0" />
      <AddingLedge
        out={beside ? { ...wayOut, onOpen: onClose } : null}
        back={picking.isOpen ? cancel : form ? back : toForm}
        wayOn={picking.isOpen ? use : form && add}
      >
        {!beside && form && bar}
        {!beside && form && progress}
        {beside
          ? step
          : !picking.isOpen && !waits && ((form && notAdded) || step)}
        {!beside && question}
      </AddingLedge>
      <main
        ref={mainRef}
        className="adding-work outline-none"
        tabIndex={-1}
        aria-busy={saving}
      >
        <div className="adding-hung">
          <FramedPicture
            className="adding-picture"
            artwork={{ sha256: BLACK_FINISH, ...shape, orientation: null }}
            state={shown ? "loaded" : "loading"}
            image={
              shown
                ? {
                    src: shown.src,
                    alt: words.picture,
                    draggable: false,
                    style: isCropped ? croppedStyle(size, crop) : undefined,
                  }
                : { alt: "" }
            }
            screen={
              // Known before the picture shows.
              cropping.toKeep.isOn ? BARE_SCREEN : wholeScreen(picture, screen)
            }
          />
        </div>
        {picking.isOpen ? (
          <FolderPicker
            list={work.list}
            picking={picking}
            keyboardHeight={keyboardSpace?.["--keyboard-height"]}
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
            place,
            end: (
              <SavedAs
                ref={fileRef}
                picture={picture}
                crop={isCropped ? saved : null}
                work={work}
                typed={typed}
                afterPress={afterPress}
              />
            ),
            foot: footOf(
              <>
                {bar}
                {progress}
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
