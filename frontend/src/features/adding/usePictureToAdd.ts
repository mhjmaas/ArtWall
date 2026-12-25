import { useEffect, useRef, useState } from "react";
import {
  startPicture,
  type PictureTask,
  type PictureToAdd,
} from "./pictureToAdd";

export interface ChosenPicture {
  /** Null until one is chosen. */
  picture: PictureToAdd | null;
  /** Take a file in the place of the one before it. */
  choose: (file: File) => void;
  tryAgain: () => void;
}

/** Keep the picture that is being added, and let go of it once its page is left. */
export function usePictureToAdd(open: boolean): ChosenPicture {
  const [picture, setPicture] = useState<PictureToAdd | null>(null);
  const taskRef = useRef<PictureTask | null>(null);
  useEffect(() => {
    if (!open) {
      taskRef.current?.drop();
      taskRef.current = null;
      setPicture(null);
    }
  }, [open]);
  return {
    picture,
    choose: (file) => {
      taskRef.current?.drop();
      taskRef.current = startPicture(file, setPicture);
    },
    tryAgain: () => taskRef.current?.tryAgain(),
  };
}
