import { PassingNotice } from "@/components/WallMessage";
import type { FileDrop } from "./useFileDrop";

/** Tells by the ledge why several files at once add nothing. */
export default function SeveralNotice({ several, forgetSeveral }: FileDrop) {
  return (
    several > 0 && (
      <PassingNotice
        // It is told again each time.
        key={several}
        text="Artwall adds one picture at a time. Drop just one."
        onPassed={forgetSeveral}
      />
    )
  );
}
