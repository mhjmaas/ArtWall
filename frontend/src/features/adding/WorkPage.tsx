import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import CardFoot from "@/components/CardFoot";
import FramedPicture, { pictureRatio } from "@/components/FramedPicture";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { usePageKeys } from "@/lib/keyboard";
import AddingLedge from "./AddingLedge";
import FileDestination from "./FileDestination";
import FolderPicker from "@/features/adding/folders/FolderPicker";
import KindOfPicture from "./KindOfPicture";
import type { PictureToAdd } from "./pictureToAdd";
import type { FolderToChoose } from "./savingApi";
import { BESIDE, BLACK_FINISH } from "./steps";
import type { NewWork } from "./useNewWork";

interface WorkPageProps {
  picture: PictureToAdd;
  work: NewWork;
  hasCurator: boolean;
  wallHref: string;
  /** Back to the picture. */
  onBack: () => void;
  onClose: () => void;
}

/** The second step of adding a picture: what it is, and where it goes. */
export default function WorkPage({
  picture,
  work,
  hasCurator,
  wallHref,
  onBack,
  onClose,
}: WorkPageProps) {
  const beside = useMediaQuery(BESIDE);
  // The folder that is chosen in the list, while that takes the place of the form.
  const [picking, setPicking] = useState<{
    chosen: FolderToChoose | null;
  } | null>(null);
  const [from, setFrom] = useState<"right" | "left">("right");
  const mainRef = useRef<HTMLElement>(null);
  const folderRef = useRef<HTMLButtonElement>(null);
  const kindRef = useRef<HTMLSelectElement>(null);
  const { shown, problem: notSent } = picture;
  const { folder, missing, problem, saving, stops } = work;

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
    wrong?.parentElement?.scrollIntoView({ block: "nearest" });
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
  usePageKeys({ Escape: picking ? stopPicking : onClose });

  const failed = problem !== null || notSent !== null;
  const back = (
    <button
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
      type="button"
      className="button button-filled"
      aria-disabled={saving}
      aria-busy={saving}
      onClick={work.save}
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
    <button type="button" className="button" onClick={stopPicking}>
      {beside ? "Cancel" : "Back"}
    </button>
  );
  const use = (
    <button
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
  const step = <p className="adding-step">Step 2 of 2</p>;
  const footOf = (parts: ReactNode) => beside && <CardFoot>{parts}</CardFoot>;

  const destination = (
    <FileDestination
      picture={picture}
      work={work}
      folderRef={folderRef}
      picking={picking !== null}
      onPick={() => setPicking({ chosen: folder })}
      onAskKind={beside ? null : () => kindRef.current?.focus()}
    />
  );
  return (
    <div className="wall-surface adding-page">
      <AddingLedge
        wall={beside ? { href: wallHref, onOpen: onClose } : null}
        back={picking ? cancel : back}
        wayOn={picking ? use : add}
      >
        {beside ? step : !picking && (notAdded || step)}
      </AddingLedge>
      <main
        ref={mainRef}
        className="adding-work outline-none"
        tabIndex={-1}
        aria-busy={saving}
      >
        <div className="adding-side" style={pictureRatio(shape(shown))}>
          <div className="adding-hung">
            <FramedPicture
              className="adding-picture"
              artwork={{ sha256: BLACK_FINISH, ...shape(shown) }}
              state={shown ? "loaded" : "loading"}
              image={
                shown
                  ? { src: shown.src, alt: "Your picture", draggable: false }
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
          <section
            className="adding-card adding-details label-card"
            aria-label="Details"
            data-from={from}
          >
            <h1>Details</h1>
            <KindOfPicture ref={kindRef} work={work} hasCurator={hasCurator} />
            {!beside && (
              <div className="adding-destination">{destination}</div>
            )}
            {footOf(
              <>
                {notAdded}
                {back}
                {add}
              </>,
            )}
          </section>
        )}
      </main>
    </div>
  );
}

function shape(shown: PictureToAdd["shown"]) {
  return {
    width: shown?.width ?? null,
    height: shown?.height ?? null,
    orientation: null,
  };
}
