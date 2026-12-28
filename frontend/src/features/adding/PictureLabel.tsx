import type { ReactNode } from "react";
import { useMessages } from "@/hooks/useMessages";
import { fitsFrame } from "@/lib/artworkShape";
import CropControls from "@/features/adding/crop/CropControls";
import KeepChoice from "@/features/adding/crop/KeepChoice";
import AlikeNote, { type WorksAlike } from "@/features/adding/known/AlikeNote";
import KnownNote from "@/features/adding/known/KnownNote";
import { hangs } from "@/features/adding/known/known";
import type { Cropping } from "@/features/adding/crop/useCrop";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "./language/messages";
import type { PictureToAdd, ShownPicture } from "./pictureToAdd";
import { pictureProblemWords, type PictureProblem } from "./problems";
import { percentOf } from "@/features/adding/sending/progress";
import SendingBar from "@/features/adding/sending/SendingBar";
import { isSoft } from "./steps";

function Problem({
  problem,
  file,
}: {
  problem: PictureProblem;
  file: PictureToAdd["file"];
}) {
  const { title, advice, note } = pictureProblemWords(
    problem,
    useMessages(messages),
    useMessages(sharedMessages),
  );
  return (
    <div role="alert" className="adding-words">
      <h1>{title}</h1>
      <p>{advice}</p>
      {note && <p className="adding-soft">{note}</p>}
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
  const { arriving } = useMessages(messages);
  const isSent = picture.sent === 1;
  let words = arriving.sent(percentOf(picture.sent), (share) => share);
  if (picture.retrying) {
    words = <>{arriving.tryingAgain}</>;
  } else if (isSent) {
    words = <>{arriving.makingPreview}</>;
  }
  return (
    <>
      <p className="adding-sending">{words}</p>
      {!isSent && !onMat && <SendingBar sent={picture.sent} />}
      <p className="adding-soft">
        {picture.isTiff ? arriving.tiffNeedsPreview : arriving.needsPreview}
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
  const { whole } = useMessages(messages);
  let words = whole.withMat;
  if (fitsFrame(shown)) {
    words = whole.fits;
  } else if (!offersMats) {
    words = whole.onBlack;
  }
  return (
    <>
      {!isThere && <p>{words}</p>}
      {isSoft(shown) && (
        <p className="adding-note">{whole.soft(shown.width, shown.height)}</p>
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
  const words = useMessages(messages);
  const { shown, problem, needsPreview, known } = picture;
  // The main button leads to the work while the picture is whole.
  const croppedFrom = cropping.isOn && hangs(known) ? known.artwork : null;
  return (
    <section className="adding-label label-card" aria-label={words.picture}>
      {problem ? (
        <Problem problem={problem} file={picture.file} />
      ) : (
        <div className="adding-words">
          <h1>{words.picture}</h1>
          <KeepChoice {...cropping} />
          {!shown && needsPreview && (
            <WaitingForPreview picture={picture} onMat={waitsOnMat} />
          )}
          {!shown && !needsPreview && (
            <p role="status">
              {picture.retrying ? (
                words.arriving.tryingAgain
              ) : (
                <span className="appears-delayed">
                  {words.arriving.gettingReady}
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
