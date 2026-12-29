import { useRef, type KeyboardEvent } from "react";
import FramedPicture, {
  BARE_SCREEN,
  type ScreenView,
} from "@/components/FramedPicture";
import BlankMat from "@/features/adding/arriving/BlankMat";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { BLACK_FINISH } from "@/features/adding/steps";
import { messages as addingMessages } from "@/features/adding/language/messages";
import { useLingering } from "@/hooks/useLingering";
import { useMessages } from "@/hooks/useMessages";
import { fitsFrame } from "@/lib/artworkShape";
import { KEY_ZOOM, lookedAside, WIDEST, zoomedTo } from "./geometry";
import { messages } from "./messages";
import { croppedStyle, wholeStyle } from "./pictureStyle";
import type { Cropping } from "./useCrop";
import { useCropGestures } from "./useCropGestures";

/** How far an arrow key looks, as a part of the Frame, and how far with Shift. */
const STEP = 0.03;
const LARGE_STEP = 0.15;
const ARROWS: Partial<Record<string, readonly [number, number]>> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};

interface CropFrameProps {
  picture: PictureToAdd;
  /** How the Frame looks until there is a picture to see. */
  board: ScreenView;
  /** How the Frame shows the picture while it is whole. */
  screen: ScreenView;
  cropping: Cropping;
}

/** The Frame, which stands still. A whole picture hangs in its mat. For a crop, the user
 * moves and zooms the picture behind it, and what falls away stays on the wall. */
export default function CropFrame({
  picture,
  board,
  screen,
  cropping,
}: CropFrameProps) {
  const { picture: name } = useMessages(addingMessages);
  const { keys } = useMessages(messages);
  const { shown, problem } = picture;
  const pictureRef = useRef<HTMLImageElement>(null);
  // The mat stays behind the picture until that has faded in. The page may also open
  // with a picture that is there already.
  const fadesIn = useLingering(!shown, pictureRef);
  const areaRef = useRef<HTMLDivElement>(null);
  const screenRef = useRef<HTMLDivElement>(null);
  const { isOn, size, crop, glide, change } = cropping;
  const held = useCropGestures(areaRef, screenRef, cropping);

  const press = (event: KeyboardEvent) => {
    if (event.ctrlKey || event.altKey || event.metaKey) {
      return;
    }
    const arrow = ARROWS[event.key];
    if (arrow) {
      const step = event.shiftKey ? LARGE_STEP : STEP;
      const [across, down] = arrow;
      change(
        (from) => lookedAside(size, from, across * step, down * step),
        "quick",
      );
    } else if (event.key === "+" || event.key === "=") {
      change((from) => zoomedTo(size, from, from.zoom * KEY_ZOOM), "quick");
    } else if (event.key === "-") {
      change((from) => zoomedTo(size, from, from.zoom / KEY_ZOOM), "quick");
    } else if (event.key === "0") {
      change(() => WIDEST, "lift");
    } else {
      return;
    }
    event.preventDefault();
  };

  const style = isOn
    ? croppedStyle(size, crop, glide)
    : wholeStyle(size, screen, glide ?? "mat");
  const seen = shown ?? picture.size;
  const shape = isOn || !seen ? { width: 16, height: 9 } : seen;
  const isCut = !shown && picture.needsPreview && picture.sent < 1;
  return (
    <div
      ref={areaRef}
      className="adding-frame"
      // Nothing hangs in it, and nothing will.
      data-refused={problem?.about === "file" || undefined}
      data-fits={(!isOn && shown && fitsFrame(shown)) || undefined}
      data-cropping={isOn || undefined}
      data-held={held || undefined}
      {...(isOn && {
        // The keys have to reach the page, and not a screen reader.
        role: "application",
        tabIndex: 0,
        "aria-label": keys,
        onKeyDown: press,
      })}
    >
      <div ref={screenRef} className="crop-rest" aria-hidden="true">
        {shown && <img src={shown.src} alt="" draggable={false} style={style} />}
      </div>
      <FramedPicture
        className="adding-picture"
        artwork={{ sha256: BLACK_FINISH, ...shape, orientation: null }}
        state={shown ? "loaded" : "loading"}
        image={
          shown
            ? {
                src: shown.src,
                alt: name,
                draggable: false,
                style,
                ref: pictureRef,
                className: fadesIn ? "picture-arrives" : undefined,
              }
            : null
        }
        screen={shown ? (isOn ? BARE_SCREEN : screen) : board}
        behind={
          (!shown || fadesIn) &&
          !problem &&
          board.color && (
            <BlankMat
              sent={isCut ? picture.sent : null}
              isOpen={seen !== null && !isCut}
              isOver={shown !== null}
            />
          )
        }
      />
    </div>
  );
}
