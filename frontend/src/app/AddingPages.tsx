import type { ComponentProps } from "react";
import ChoosePage from "@/features/adding/leaving/ChoosePage";
import { useFilePicker } from "@/features/adding/useFilePicker";
import { wallPath } from "@/lib/navigation/routing";
import AddingScreen from "./AddingScreen";

type AddingPagesProps = Omit<
  ComponentProps<typeof AddingScreen>,
  "picture" | "offer"
>;

/** Adding a picture, or the way to choose one while there is none. */
export default function AddingPages(props: AddingPagesProps) {
  const { chosen, filters, covered, onClose } = props;
  // It stays in the page when the picture goes, or its choice would reach nobody.
  const picker = useFilePicker({ choose: chosen.choose });
  const { picture, offer } = chosen;
  return (
    <>
      {picker.input}
      {picture ? (
        <AddingScreen
          {...props}
          picture={picture}
          offer={
            offer && {
              ...offer,
              drop: () => {
                offer.drop();
                picker.open();
              },
            }
          }
        />
      ) : (
        !covered && (
          <ChoosePage
            search={chosen.search}
            wallHref={wallPath(filters)}
            onChoose={picker.open}
            onClose={onClose}
          />
        )
      )}
    </>
  );
}
