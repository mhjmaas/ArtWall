import type { Size } from "@/features/adding/crop/geometry";
import { count } from "./count";

/** What a picture needs one way or the other to be sharp on a Frame. */
export const SHARP: Size = { width: 1920, height: 1080 };

/** Note that a picture has few pixels for a Frame. */
export default function SoftNote({ what, size }: { what: string; size: Size }) {
  return (
    <p className="adding-note">
      {what} has {count(size.width)} × {count(size.height)} pixels, and the Frame
      shows 3,840 × 2,160. It can look soft there.
    </p>
  );
}
