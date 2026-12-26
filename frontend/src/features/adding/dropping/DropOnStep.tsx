import SeveralNotice from "./SeveralNotice";
import { useFileDrop } from "./useFileDrop";

/** Takes a file that is dropped anywhere on the first step of adding a picture. */
export default function DropOnStep({
  take,
}: {
  /** Null while something else is in front of the step. */
  take: ((file: File) => void) | null;
}) {
  const drop = useFileDrop(take);
  return (
    <div className="adding-notice">
      <SeveralNotice {...drop} />
    </div>
  );
}
