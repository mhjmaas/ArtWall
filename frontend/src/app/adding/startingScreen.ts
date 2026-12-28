import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import type { Sender } from "@/features/sending/api";
import { UNKNOWN_WIDTH } from "@/features/sending/useSending";

/** Shadowbox in Polar, as long as no Frame has told its mats. The server has it in
 * backend/src/artwall/sending/mock.py. */
const USUAL_MAT: ScreenView = { matWidth: 11, color: "#eeeeea" };

/** How a Frame shows a picture that does not fit it, as the send panel starts. */
export function startingScreen(sender: Sender | null): ScreenView {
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
