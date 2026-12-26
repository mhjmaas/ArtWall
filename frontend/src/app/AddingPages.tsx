import type { ComponentProps } from "react";
import ChoosePage from "@/features/adding/leaving/ChoosePage";
import ReadOnlyPage from "@/features/adding/read-only/ReadOnlyPage";
import { useFilePicker } from "@/features/adding/useFilePicker";
import { wallPath } from "@/lib/navigation/routing";
import AddingScreen from "./AddingScreen";
import type { StoppedAdding } from "./useAdding";

interface AddingPagesProps
  extends Omit<ComponentProps<typeof AddingScreen>, "picture" | "offer"> {
  stopped: StoppedAdding | null;
  /** A dropped file takes the place of the picture from before, once that goes. */
  hasDropped: boolean;
}

/** Adding a picture, or the way to choose one while there is none. */
export default function AddingPages({
  stopped,
  hasDropped,
  ...props
}: AddingPagesProps) {
  const { chosen, filters, covered, onClose } = props;
  // It stays in the page when the picture goes, or its choice would reach nobody.
  const picker = useFilePicker({ choose: chosen.choose });
  const { picture, offer } = chosen;
  const wallHref = wallPath(filters);
  if (stopped) {
    return (
      <>
        {picker.input}
        <ReadOnlyPage
          wallHref={wallHref}
          onTryAgain={async () => {
            if (await stopped.tryAgain()) {
              // Browsers may not open it any more after a long wait. The page that
              // comes now has a button for it.
              picker.open();
            }
          }}
          onDrop={stopped.hold}
          onClose={onClose}
        />
      </>
    );
  }
  return (
    <>
      {picker.input}
      {picture ? (
        <AddingScreen
          // Nothing of the picture before it stays with one that was dropped on it.
          key={chosen.replaced}
          {...props}
          picture={picture}
          offer={
            offer && {
              ...offer,
              drop: () => {
                offer.drop();
                if (!hasDropped) {
                  picker.open();
                }
              },
            }
          }
        />
      ) : (
        !covered && (
          <ChoosePage
            search={chosen.search}
            wallHref={wallHref}
            onChoose={picker.open}
            onDrop={chosen.choose}
            onClose={onClose}
          />
        )
      )}
    </>
  );
}
