import { useEffect, useRef, useState } from "react";
import type { ReceivedPicture } from "./api";
import {
  startPicture,
  type PictureTask,
  type PictureToAdd,
} from "./pictureToAdd";
import type { PictureProblem } from "./problems";

export interface ChosenPicture {
  /** Null until one is chosen. */
  picture: PictureToAdd | null;
  /** Take a file in the place of the one before it. */
  choose: (file: File) => void;
  tryAgain: () => void;
  /** Wait until all of it arrived, and return what the server knows. From then on
   * it stays there when the page is left, because the server is about to save it. Fails
   * at once when the signal says that nobody waits any more. */
  startSaving: (signal: AbortSignal) => Promise<ReceivedPicture>;
  /** It was not saved, so leaving lets go of it again. */
  stopSaving: () => void;
  /** The picture itself tells what is wrong, such as that it did not arrive. */
  problem: () => PictureProblem | null;
}

/** Fail once a signal is given. */
function aborted(signal: AbortSignal): Promise<never> {
  return new Promise((_, reject) =>
    signal.addEventListener("abort", () =>
      reject(new Error("Nobody waits for it any more")),
    ),
  );
}

/** Keep the picture that is being added, and let go of it once its page is left. */
export function usePictureToAdd(open: boolean): ChosenPicture {
  const [picture, setPicture] = useState<PictureToAdd | null>(null);
  const taskRef = useRef<PictureTask | null>(null);
  const savingRef = useRef(false);
  const problemRef = useRef<PictureProblem | null>(null);
  const tell = (told: PictureToAdd) => {
    problemRef.current = told.problem;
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
    startSaving: async (signal) => {
      const task = taskRef.current;
      if (!task) {
        throw new Error("No picture is chosen");
      }
      if (problemRef.current) {
        task.tryAgain();
      }
      const received = await Promise.race([task.arrival(), aborted(signal)]);
      if (taskRef.current !== task) {
        throw new Error("The page was left");
      }
      savingRef.current = true;
      return received;
    },
    stopSaving: () => {
      savingRef.current = false;
    },
    problem: () => problemRef.current,
  };
}
