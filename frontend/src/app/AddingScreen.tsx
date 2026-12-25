import { useState } from "react";
import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import AddingPage from "@/features/adding/AddingPage";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import type { AddedPicture } from "@/features/adding/savingApi";
import { useNewWork } from "@/features/adding/useNewWork";
import type { ChosenPicture } from "@/features/adding/usePictureToAdd";
import WorkPage from "@/features/adding/WorkPage";
import { useStoredModel } from "@/features/curator/useStoredModel";
import type { Sender } from "@/features/sending/api";
import { useSender } from "@/features/sending/useSender";
import { UNKNOWN_WIDTH } from "@/features/sending/useSending";
import type { Frames } from "@/hooks/useFrames";
import { wallPath } from "@/lib/navigation/routing";
import type { FilterState } from "@/lib/wallState";

/** Shadowbox in Polar, as long as no Frame has told its mats. The server has it in
 * backend/src/artwall/sending/mock.py. */
const USUAL_MAT: ScreenView = { matWidth: 11, color: "#eeeeea" };

/** How a Frame shows a picture that does not fit it, as the send panel starts. */
function startingScreen(sender: Sender | null): ScreenView {
  if (!sender || sender.mats_status === "unknown") {
    return USUAL_MAT;
  }
  const { start_mat: mat, mat_types: types, mat_colors: colors } = sender;
  const type = types.find(({ id }) => id === mat?.type);
  const color = colors.find(({ id }) => id === mat?.color);
  return type && color
    ? { matWidth: type.width_percent ?? UNKNOWN_WIDTH, color: color.value }
    : BARE_SCREEN;
}

interface AddingScreenProps {
  picture: PictureToAdd;
  chosen: ChosenPicture;
  frames: Frames;
  filters: FilterState;
  onAdded: (added: AddedPicture) => void;
  onClose: () => void;
}

/** Adding a picture in two steps: how it looks on the favorite Frame, with the mat that
 * it would start with there, and then what it is and where it goes. */
export default function AddingScreen({
  picture,
  chosen,
  frames,
  filters,
  onAdded,
  onClose,
}: AddingScreenProps) {
  const { sender } = useSender(
    frames.favorite?.id ?? null,
    undefined,
    frames.household !== null,
  );
  const { model } = useStoredModel();
  const { selectedFolders } = filters;
  const work = useNewWork({
    picture,
    chosen,
    wallFolder: selectedFolders.length === 1 ? selectedFolders[0] : null,
    onAdded,
  });
  const [onWork, setOnWork] = useState(false);
  const wallHref = wallPath(filters);
  // Artwall may only refuse the file once the user went on.
  if (onWork && !picture.problem?.aboutFile) {
    return (
      <WorkPage
        picture={picture}
        work={work}
        hasCurator={model?.connected ?? false}
        wallHref={wallHref}
        onBack={() => setOnWork(false)}
        onClose={onClose}
      />
    );
  }
  return (
    <AddingPage
      picture={picture}
      screen={startingScreen(sender)}
      wallHref={wallHref}
      onChoose={(file) => {
        setOnWork(false);
        chosen.choose(file);
      }}
      onTryAgain={chosen.tryAgain}
      onNext={() => setOnWork(true)}
      onClose={onClose}
    />
  );
}
