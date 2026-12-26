import type { ReactNode } from "react";
import { fitsFrame } from "@/lib/artworkShape";
import CropControls from "@/features/adding/crop/CropControls";
import KeepChoice from "@/features/adding/crop/KeepChoice";
import AlikeNote, { type WorksAlike } from "@/features/adding/known/AlikeNote";
import KnownNote from "@/features/adding/known/KnownNote";
import { hangs } from "@/features/adding/known/known";
import type { Cropping } from "@/features/adding/crop/useCrop";
import type { PictureToAdd, ShownPicture } from "./pictureToAdd";
import { TRYING_AGAIN, type PictureProblem } from "./problems";
import { percentOf } from "@/features/adding/sending/progress";
import SendingBar from "@/features/adding/sending/SendingBar";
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
function WaitingForPreview({
  picture,
  onMat,
}: {
  picture: PictureToAdd;
  /** The Frame shows how much is sent, on its mat. */
  onMat: boolean;
}) {
  const isSent = picture.sent === 1;
  let words = `Sending your picture, ${percentOf(picture.sent)}%`;
  if (picture.retrying) {
    words = TRYING_AGAIN;
  } else if (isSent) {
    words = "Making a preview…";
  }
  return (
    <>
      <p className="adding-sending">{words}</p>
      {!isSent && !onMat && <SendingBar sent={picture.sent} />}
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
  isThere,
}: {
  shown: ShownPicture;
  offersMats: boolean;
  /** It is on the wall already, so it will not start with anything. */
  isThere: boolean;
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
      {!isThere && <p>{words}</p>}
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
  /** The Frame has a mat while the picture is on its way. */
  waitsOnMat: boolean;
  alike: WorksAlike;
  /** What finishes the step, where that is not on the ledge. */
  foot: ReactNode;
}

/** What there is to say about the picture that is being added. */
export default function PictureLabel({
  picture,
  cropping,
  offersMats,
  waitsOnMat,
  alike,
  foot,
}: PictureLabelProps) {
  const { shown, problem, needsPreview, known } = picture;
  // The main button leads to the work while the picture is whole.
  const croppedFrom = cropping.isOn && hangs(known) ? known.artwork : null;
  return (
    <section className="adding-label label-card" aria-label="Your picture">
      {problem ? (
        <Problem problem={problem} file={picture.file} />
      ) : (
        <div className="adding-words">
          <h1>Your picture</h1>
          <KeepChoice {...cropping} />
          {!shown && needsPreview && (
            <WaitingForPreview picture={picture} onMat={waitsOnMat} />
          )}
          {!shown && !needsPreview && (
            <p role="status">
              {picture.retrying ? (
                TRYING_AGAIN
              ) : (
                <span className="appears-delayed">
                  Getting your picture ready…
                </span>
              )}
            </p>
          )}
          {shown && !cropping.isOn && (
            <WholePicture
              shown={shown}
              offersMats={offersMats}
              isThere={hangs(known)}
            />
          )}
          <KnownNote
            known={known}
            isCropped={cropping.isOn}
            way={croppedFrom && alike.wayTo(croppedFrom)}
            details={croppedFrom && alike.detailsOf(croppedFrom)}
          />
          <AlikeNote {...alike} />
          {shown && cropping.isOn && (
            <CropControls cropping={cropping} moves={picture.moves} />
          )}
        </div>
      )}
      {foot}
    </section>
  );
}
