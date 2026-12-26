import { useEffect } from "react";
import { checkKept } from "@/features/adding/leaving/keptPicture";
import type { StartAdding } from "@/features/adding/useFilePicker";
import {
  usePictureToAdd,
  type ChosenPicture,
} from "@/features/adding/usePictureToAdd";
import type { useNavigation } from "./useNavigation";

interface Adding {
  toAdd: ChosenPicture;
  /** What pressing "Add a picture" or "Add another" leads to. */
  addPicture: StartAdding;
}

/** The picture that is being added, with the ways to its page and away from it. */
export function useAdding(
  navigation: ReturnType<typeof useNavigation>,
  atWall: boolean,
): Adding {
  const { adding } = navigation.view;
  const toAdd = usePictureToAdd(adding);
  const isEmpty = adding && !toAdd.picture && toAdd.search === "nothing";
  useEffect(() => {
    if (isEmpty) {
      navigation.leaveAdding();
    }
  }, [isEmpty]);
  useEffect(() => {
    if (atWall) {
      void checkKept();
    }
  }, [atWall]);
  return {
    toAdd,
    addPicture: {
      choose: (file) => {
        toAdd.choose(file);
        navigation.openAdding();
      },
      goOn: () => {
        const goesOn = toAdd.goOnFromPress();
        if (goesOn) {
          navigation.openAdding();
        }
        return goesOn;
      },
    },
  };
}
