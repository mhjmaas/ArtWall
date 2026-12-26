import type { ReactNode } from "react";
import { fitsFrame } from "@/lib/artworkShape";
import CropControls from "@/features/adding/crop/CropControls";
import KeepChoice from "@/features/adding/crop/KeepChoice";
import KnownNote, { type OpenWork } from "@/features/adding/known/KnownNote";
import { hangs } from "@/features/adding/known/known";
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
  /** The way to the work that is there already. */
  way: OpenWork | null;
  /** What finishes the step, where that is not on the ledge. */
  foot: ReactNode;
}

/** What there is to say about the picture that is being added. */
export default function PictureLabel({
  picture,
  cropping,
  offersMats,
  way,
  foot,
}: PictureLabelProps) {
  const { shown, problem, needsPreview, known } = picture;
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
            <WholePicture
              shown={shown}
              offersMats={offersMats}
              isThere={hangs(known)}
            />
          )}
          <KnownNote
            known={known}
            isCropped={cropping.isOn}
            // The main button leads there while the picture is whole.
            way={cropping.isOn ? way : null}
          />
          {shown && cropping.isOn && (
            <CropControls cropping={cropping} moves={picture.moves} />
          )}
        </div>
      )}
      {foot}
    </section>
  );
}
