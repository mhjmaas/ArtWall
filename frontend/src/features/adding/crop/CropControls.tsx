import type { KeyboardEvent, ReactNode } from "react";
import { isSoft } from "@/features/adding/steps";
import { useMessages } from "@/hooks/useMessages";
import { hintOf, leftOf } from "./cropWords";
import {
  isUntouched,
  KEY_ZOOM,
  maxZoom,
  WIDEST,
  zoomedTo,
} from "./geometry";
import { messages } from "./messages";
import type { Cropping } from "./useCrop";

const BUTTON_ZOOM = 1.25;
const SLIDER_KEYS: Partial<Record<string, number>> = {
  ArrowRight: KEY_ZOOM,
  ArrowUp: KEY_ZOOM,
  ArrowLeft: 1 / KEY_ZOOM,
  ArrowDown: 1 / KEY_ZOOM,
};
/** A zoom this close to its end is there. */
const SLACK = 0.001;

function ZoomButton({
  name,
  unavailable,
  onPress,
  children,
}: {
  name: string;
  unavailable: boolean;
  onPress: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      className="button button-icon"
      aria-label={name}
      title={name}
      aria-disabled={unavailable}
      onClick={() => {
        if (!unavailable) {
          onPress();
        }
      }}
    >
      <svg
        width="20"
        height="20"
        viewBox="0 0 20 20"
        stroke="currentColor"
        strokeWidth="2"
        aria-hidden="true"
      >
        {children}
      </svg>
    </button>
  );
}

/** What the label says of a crop, with the slider that zooms it. */
export default function CropControls({
  cropping: { size, crop, saved, change },
  moves,
}: {
  cropping: Cropping;
  /** It is a moving picture. */
  moves: boolean;
}) {
  const words = useMessages(messages);
  const most = maxZoom(size);
  const untouched = isUntouched(crop);
  const zoomBy = (factor: number) =>
    change((from) => zoomedTo(size, from, from.zoom * factor), "quick");
  const pressOnSlider = (event: KeyboardEvent) => {
    const factor = SLIDER_KEYS[event.key];
    const modified = event.ctrlKey || event.altKey || event.metaKey;
    if (factor && !modified) {
      event.preventDefault();
      zoomBy(factor);
    }
  };
  return (
    <>
      <div>
        <p className="crop-left" aria-live="polite">
          {words.left[leftOf(size, crop)]}
        </p>
        <p className="adding-soft">{words.hint[hintOf(size, crop)]}</p>
      </div>
      <div className="crop-zoom">
        <ZoomButton
          name={words.zoom.out}
          unavailable={crop.zoom < 1 + SLACK}
          onPress={() => zoomBy(1 / BUTTON_ZOOM)}
        >
          <path d="M3 10h14" />
        </ZoomButton>
        <input
          type="range"
          min={0}
          max={1}
          step={0.001}
          // Equal steps for equal factors.
          value={most > 1 ? Math.log(crop.zoom) / Math.log(most) : 0}
          aria-label={words.zoom.label}
          aria-valuetext={words.zoom.times(crop.zoom)}
          onChange={(event) => {
            const zoom = most ** event.target.valueAsNumber;
            change((from) => zoomedTo(size, from, zoom), null);
          }}
          onKeyDown={pressOnSlider}
        />
        <ZoomButton
          name={words.zoom.in}
          unavailable={crop.zoom > most - SLACK}
          onPress={() => zoomBy(BUTTON_ZOOM)}
        >
          <path d="M10 3v14M3 10h14" />
        </ZoomButton>
      </div>
      <button
        type="button"
        className="text-link crop-start-over"
        aria-disabled={untouched}
        onClick={() => {
          if (!untouched) {
            change(() => WIDEST, "lift");
          }
        }}
      >
        {words.startOver}
      </button>
      {isSoft(saved) && (
        <p className="adding-note">{words.soft(saved.width, saved.height)}</p>
      )}
      {moves && <p className="adding-note">{words.moves}</p>}
    </>
  );
}
