import { useEffect, useRef, useState } from "react";
import type { ReceivedPicture } from "./api";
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
  /** Wait until all of it arrived, and return what the server knows. From then on
   * it stays there when the page is left, because the server is about to save it. */
  startSaving: () => Promise<ReceivedPicture>;
  /** It was not saved, so leaving lets go of it again. */
  stopSaving: () => void;
  /** The picture itself tells what is wrong, such as that it did not arrive. */
  hasProblem: () => boolean;
}

/** Keep the picture that is being added, and let go of it once its page is left. */
export function usePictureToAdd(open: boolean): ChosenPicture {
  const [picture, setPicture] = useState<PictureToAdd | null>(null);
  const taskRef = useRef<PictureTask | null>(null);
  const savingRef = useRef(false);
  const problemRef = useRef(false);
  const tell = (told: PictureToAdd) => {
    problemRef.current = told.problem !== null;
    setPicture(told);
  };
  useEffect(() => {
    if (!open) {
      taskRef.current?.drop(savingRef.current);
      taskRef.current = null;
      savingRef.current = false;
      setPicture(null);
    }
  }, [open]);
  const tryAgain = () => taskRef.current?.tryAgain();
  return {
    picture,
    choose: (file) => {
      taskRef.current?.drop(false);
      taskRef.current = startPicture(file, tell);
    },
    tryAgain,
    startSaving: async () => {
      const task = taskRef.current;
      if (!task) {
        throw new Error("No picture is chosen");
      }
      if (problemRef.current) {
        task.tryAgain();
      }
      const received = await task.arrival();
      if (taskRef.current !== task) {
        throw new Error("The page was left");
      }
      savingRef.current = true;
      return received;
    },
    stopSaving: () => {
      savingRef.current = false;
    },
    hasProblem: () => problemRef.current,
  };
}
