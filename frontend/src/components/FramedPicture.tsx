import type { ComponentProps, CSSProperties, ReactNode, Ref } from "react";
import type { Artwork } from "@/lib/api";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { displayedSize, type StoredShape } from "@/lib/artworkShape";

export type PictureState = "loading" | "loaded" | "unavailable";

type FrameFinish = "black" | "walnut" | "oak" | "white";

// Ten equal shares, so black ash is the most common frame and white the rarest.
const FRAME_FINISHES: readonly FrameFinish[] = [
  "black",
  "walnut",
  "black",
  "oak",
  "black",
  "black",
  "oak",
  "walnut",
  "black",
  "white",
];

/** Choose a frame from the content hash, so an artwork always keeps its frame. */
function frameFinish(sha256: string): FrameFinish {
  const share = Number.parseInt(sha256.slice(0, 8), 16) % FRAME_FINISHES.length;
  return FRAME_FINISHES[share] ?? "black";
}

// The shape of the Frame, used when there is no picture shape to follow.
const DEFAULT_SIZE = { width: 16, height: 9 };

interface PictureRatio extends CSSProperties {
  "--picture-ratio": number;
}

/** How the Frame's 16:9 screen shows an artwork. */
export interface ScreenView {
  /** In percent of the screen's width at both sides, and of its height above and
   * below. */
  matWidth: number;
  /** The mat's color. Null without one, where the TV leaves the rest black. */
  color: string | null;
}

/** Without a mat, where the TV leaves the rest black. */
export const BARE_SCREEN: ScreenView = { matWidth: 0, color: null };

interface ScreenStyle extends CSSProperties {
  "--artwork-ratio": number;
  "--mat-width": string;
  "--mat-color"?: string;
}

function screenStyle(artwork: StoredShape, screen: ScreenView): ScreenStyle {
  return {
    "--artwork-ratio": pictureRatio(artwork)["--picture-ratio"],
    "--mat-width": `${screen.matWidth}%`,
    "--mat-color": screen.color ?? undefined,
  };
}

/** Style an element with the shape of a picture, which is 16:9 while unknown. */
export function pictureRatio(artwork: StoredShape | null): PictureRatio {
  const { width, height } = (artwork && displayedSize(artwork)) ?? DEFAULT_SIZE;
  return { "--picture-ratio": width / height };
}

interface FramedPictureProps {
  artwork: StoredShape & Pick<Artwork, "sha256">;
  state: PictureState;
  /** Null while there is nothing to show at all. */
  image: ComponentProps<"img"> | null;
  /** A smaller version of the same picture, shown until the picture arrives. */
  preview?: ComponentProps<"img">;
  /** Show the artwork whole on the Frame's screen, instead of in its own shape. */
  screen?: ScreenView;
  /** What is on the screen or its mat, behind the picture. */
  behind?: ReactNode;
  /** Sizes the place; the frame fits the artwork's shape inside it. */
  className: string;
  /** What hangs around the frame, such as a label. */
  children?: ReactNode;
  ref?: Ref<HTMLDivElement>;
}

export default function FramedPicture({
  artwork,
  state,
  image,
  preview,
  screen,
  behind,
  className,
  children,
  ref,
}: FramedPictureProps) {
  const words = useMessages(sharedMessages);
  const unavailable = state === "unavailable";
  const onScreen = screen && !unavailable;
  return (
    <div
      ref={ref}
      className={`picture-place ${className}`}
      // A narrow frame has no room for the message, so a missing picture is 16:9.
      style={pictureRatio(unavailable || screen ? null : artwork)}
      data-picture={state}
    >
      <div className="framed-picture" data-frame={frameFinish(artwork.sha256)}>
        <div
          className="picture-opening"
          data-screen={onScreen ? (screen.color ? "mat" : "bare") : undefined}
          style={onScreen ? screenStyle(artwork, screen) : undefined}
        >
          {unavailable ? (
            words.pictureUnavailable
          ) : (
            <>
              {behind}
              {preview && (
                <img {...preview} className="picture-preview" alt="" />
              )}
              {image && <img decoding="async" {...image} />}
            </>
          )}
        </div>
      </div>
      {children}
    </div>
  );
}
