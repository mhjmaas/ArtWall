import type { ComponentProps } from "react";
import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import AddingPage from "@/features/adding/AddingPage";
import type { Sender } from "@/features/sending/api";
import { useSender } from "@/features/sending/useSender";
import { UNKNOWN_WIDTH } from "@/features/sending/useSending";
import type { Frames } from "@/hooks/useFrames";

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

interface AddingScreenProps
  extends Omit<ComponentProps<typeof AddingPage>, "screen"> {
  frames: Frames;
}

/** Adding a picture, with the mat that it would start with on the favorite Frame. */
export default function AddingScreen({ frames, ...page }: AddingScreenProps) {
  const { sender } = useSender(
    frames.favorite?.id ?? null,
    undefined,
    frames.household !== null,
  );
  return <AddingPage {...page} screen={startingScreen(sender)} />;
}
