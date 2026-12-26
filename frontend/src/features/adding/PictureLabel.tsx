import type { ReactNode } from "react";
import { fitsFrame } from "@/lib/artworkShape";
import CropControls from "@/features/adding/crop/CropControls";
import KeepChoice from "@/features/adding/crop/KeepChoice";
import type { Cropping } from "@/features/adding/crop/useCrop";
import type { PictureToAdd, ShownPicture } from "./pictureToAdd";
import { TRYING_AGAIN, type PictureProblem } from "./problems";
import SendingBar, { percentOf } from "@/features/adding/sending/SendingBar";
import SoftNote, { SHARP } from "./SoftNote";

function Problem({
  problem,
  file,
}: {
  problem: PictureProblem;
  file: PictureToAdd["file"];
}) {
  return (
    <div role="alert" className="adding-words">
      <h1>{problem.title}</h1>
      <p>{problem.advice}</p>
      {problem.note && <p className="adding-soft">{problem.note}</p>}
      {problem.about === "file" && <p className="adding-soft">{file.name}</p>}
    </div>
  );
}

/** The wait for a preview, which the browser needs to show anything. */
function Waiting({ picture }: { picture: PictureToAdd }) {
  return (
    <>
      <p className="adding-sending">
        {picture.retrying
          ? TRYING_AGAIN
          : `Sending your picture, ${percentOf(picture.sent)}%`}
      </p>
      <SendingBar sent={picture.sent} />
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
        <SoftNote what="It" size={shown} />
      )}
    </>
  );
}

interface PictureLabelProps {
  picture: PictureToAdd;
  cropping: Cropping;
  /** The favorite Frame has mats, as far as is known. */
  offersMats: boolean;
  /** What finishes the step, where that is not on the ledge. */
  foot: ReactNode;
}

/** What there is to say about the picture that is being added. */
export default function PictureLabel({
  picture,
  cropping,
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
          <KeepChoice {...cropping} />
          {!shown && needsPreview && <Waiting picture={picture} />}
          {!shown && !needsPreview && picture.retrying && (
            <p role="status">{TRYING_AGAIN}</p>
          )}
          {shown && !cropping.isOn && (
            <WholePicture shown={shown} offersMats={offersMats} />
          )}
          {shown && cropping.isOn && (
            <CropControls cropping={cropping} moves={picture.moves} />
          )}
        </div>
      )}
      {foot}
    </section>
  );
}
