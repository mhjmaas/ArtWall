import type { ReactNode } from "react";
import { fitsFrame } from "@/lib/artworkShape";
import type { PictureToAdd, ShownPicture } from "./pictureToAdd";
import type { PictureProblem } from "./problems";

/** What a Frame shows, and what a picture needs one way or the other to be sharp. */
const SHARP = { width: 1920, height: 1080 };

const count = (pixels: number) => pixels.toLocaleString("en");

function Problem({ problem, file }: { problem: PictureProblem; file: File }) {
  return (
    <div role="alert" className="adding-words">
      <h1>{problem.title}</h1>
      <p>{problem.advice}</p>
      {problem.note && <p className="adding-soft">{problem.note}</p>}
      {problem.aboutFile && <p className="adding-soft">{file.name}</p>}
    </div>
  );
}

/** The wait for a preview, which the browser needs to show anything. */
function Waiting({ picture }: { picture: PictureToAdd }) {
  const percent = Math.floor(picture.sent * 100);
  return (
    <>
      <p className="adding-sending">Sending your picture, {percent}%</p>
      <div
        className="adding-bar"
        role="progressbar"
        aria-label="Sending your picture"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div style={{ width: `${percent}%` }} />
      </div>
      <p className="adding-soft">
        This browser cannot show {picture.isTiff ? "a TIFF" : "this file"}, so
        Artwall makes a preview of it first.
      </p>
    </>
  );
}

function WholePicture({
  shown,
  offersMats,
}: {
  shown: ShownPicture;
  offersMats: boolean;
}) {
  const { width, height } = shown;
  let words = "Nothing is cut off. On the Frame it starts with a mat around it.";
  if (fitsFrame(shown)) {
    words = "It fits the Frame, so it needs no mat.";
  } else if (!offersMats) {
    words =
      "Nothing is cut off. Your Frame offers no mats, so the rest of its screen stays black.";
  }
  return (
    <>
      <p>{words}</p>
      {width < SHARP.width && height < SHARP.height && (
        <p className="adding-note">
          It has {count(width)} × {count(height)} pixels, and the Frame shows
          3,840 × 2,160. It can look soft there.
        </p>
      )}
    </>
  );
}

interface PictureLabelProps {
  picture: PictureToAdd;
  /** The favorite Frame has mats, as far as is known. */
  offersMats: boolean;
  /** What finishes the step, where that is not on the ledge. */
  foot: ReactNode;
}

/** What there is to say about the picture that is being added. */
export default function PictureLabel({
  picture,
  offersMats,
  foot,
}: PictureLabelProps) {
  const { shown, problem, needsPreview } = picture;
  return (
    <section className="adding-label label-card" aria-label="Your picture">
      {problem ? (
        <Problem problem={problem} file={picture.file} />
      ) : (
        <div className="adding-words">
          <h1>Your picture</h1>
          {shown ? (
            <WholePicture shown={shown} offersMats={offersMats} />
          ) : (
            needsPreview && <Waiting picture={picture} />
          )}
        </div>
      )}
      {foot}
    </section>
  );
}
