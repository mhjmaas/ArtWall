import { useEffect, useRef, useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { requestPicture, type ReceivedPicture } from "./api";
import {
  forgetKept,
  isGone,
  readKept,
  type KeptPicture,
} from "@/features/adding/leaving/keptPicture";
import { resumePicture } from "@/features/adding/leaving/resumedPicture";
import { patiently } from "@/features/adding/sending/patience";
import {
  startPicture,
  type PictureTask,
  type PictureToAdd,
} from "./pictureToAdd";
import type { PictureProblem } from "./problems";

/** How far looking for a picture from before is, on the page without a picture. */
export type Search =
  /** The server is asked for it. */
  | "asking"
  /** The server did not answer yet. */
  | "trying"
  /** There is none, or the server did not answer at all, so the user can choose one. */
  | "choosing"
  /** There is none, and only an address led here. */
  | "nothing";

/** What to do with a picture from before. */
export interface PictureOffer {
  chosenAt: number;
  goOn: () => void;
  drop: () => void;
}

export interface ChosenPicture {
  /** Null until one is chosen, or until the one from before is there. */
  picture: PictureToAdd | null;
  search: Search;
  /** What the user did with the picture before the page went away. */
  kept: KeptPicture | null;
  /** The question whether to go on with it, until the user answers. */
  offer: PictureOffer | null;
  /** The user pressed "Add a picture", so when the page opens and finds none from before,
   * it stays for choosing one. */
  pressed: () => void;
  /** Take a file in the place of the one before it. */
  choose: (file: File) => void;
  /** Take a file, and let go of the one before it and of all that was done with it. */
  replace: (file: File) => void;
  /** Counts how often that happened. */
  replaced: number;
  /** Let go of the picture and of what is kept of it. */
  letGo: () => void;
  tryAgain: () => void;
  /** The server does not have it any more. It is sent again if the page has the file. */
  lost: () => void;
  /** What is known about it is not as it was, so ask again. */
  lookAgain: () => Promise<void>;
  /** Wait until all of it arrived, and return what the server knows. From then on
   * it stays there when the page is left, because the server is about to save it. Fails
   * at once when the signal says that nobody waits any more. After it arrived, it also
   * waits until nothing holds it. */
  startSaving: (
    signal: AbortSignal,
    untilFree: () => Promise<void>,
  ) => Promise<ReceivedPicture>;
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

/** Keep the picture that is being added, and let go of it once its page is left. When
 * the page opens without one, look for the one that is kept from before. */
export function usePictureToAdd(open: boolean): ChosenPicture {
  const { served } = useLanguage();
  const [picture, setPicture] = useState<PictureToAdd | null>(null);
  const [search, setSearch] = useState<Search>("asking");
  const [kept, setKept] = useState<KeptPicture | null>(null);
  const [asks, setAsks] = useState(false);
  const [replaced, setReplaced] = useState(0);
  const taskRef = useRef<PictureTask | null>(null);
  const latestRef = useRef<PictureToAdd | null>(null);
  const savingRef = useRef(false);
  const asksRef = useRef(false);
  const pressedRef = useRef(false);
  const lookingRef = useRef<AbortController | null>(null);

  const tell = (told: PictureToAdd) => {
    latestRef.current = told;
    setPicture(told);
  };
  const ask = (asking: boolean) => {
    asksRef.current = asking;
    setAsks(asking);
  };
  /** Stop with the picture that is there. One that stays can be gone on with later. */
  const put = (away: "stays" | "goes") => {
    taskRef.current?.drop(away === "stays");
    const id = latestRef.current?.id;
    if (away === "goes" && id) {
      forgetKept(id);
    }
    taskRef.current = null;
    latestRef.current = null;
    savingRef.current = false;
    ask(false);
    setPicture(null);
    setKept(null);
  };

  const lookFor = async (signal: AbortSignal) => {
    const found = readKept();
    const none = pressedRef.current ? "choosing" : "nothing";
    if (!found) {
      setSearch(none);
      return;
    }
    try {
      const received = await patiently(
        () => requestPicture(found.id, found.language),
        () => setSearch("trying"),
        signal,
      );
      signal.throwIfAborted();
      setKept(found);
      ask(true);
      taskRef.current = resumePicture(received, found, tell);
    } catch (error: unknown) {
      if (signal.aborted) {
        return;
      }
      if (isGone(error)) {
        forgetKept(found.id);
        setSearch(none);
      } else {
        // It stays kept, for when Artwall answers again.
        setSearch("choosing");
      }
    }
  };

  useEffect(() => {
    if (!open) {
      // While it is saved, or before the user answered, it is not lost by leaving.
      put(savingRef.current || asksRef.current ? "stays" : "goes");
      pressedRef.current = false;
      setSearch("asking");
      return;
    }
    if (taskRef.current) {
      return;
    }
    const looking = new AbortController();
    lookingRef.current = looking;
    void lookFor(looking.signal);
    return () => looking.abort();
  }, [open]);

  const choose = (file: File) => {
    // The one from before may still be looked for.
    lookingRef.current?.abort();
    taskRef.current?.drop(false);
    savingRef.current = false;
    // The form stays with what was filled in when only the file was not right.
    const language = latestRef.current?.language ?? served;
    taskRef.current = startPicture(file, language, tell);
  };

  return {
    picture,
    search,
    kept,
    offer:
      asks && kept
        ? {
            chosenAt: kept.chosenAt,
            goOn: () => ask(false),
            drop: () => {
              put("goes");
              setSearch("choosing");
            },
          }
        : null,
    pressed: () => {
      pressedRef.current = true;
    },
    choose,
    replace: (file) => {
      put("goes");
      choose(file);
      setReplaced((times) => times + 1);
    },
    replaced,
    letGo: () => put("goes"),
    tryAgain: () => taskRef.current?.tryAgain(),
    lost: () => taskRef.current?.lost(),
    lookAgain: async () => taskRef.current?.lookAgain(),
    startSaving: async (signal, untilFree) => {
      const task = taskRef.current;
      if (!task) {
        throw new Error("No picture is chosen");
      }
      if (latestRef.current?.problem) {
        task.tryAgain();
      }
      const arriveFreely = async () => {
        const received = await task.arrival();
        await untilFree();
        return received;
      };
      const received = await Promise.race([arriveFreely(), aborted(signal)]);
      if (taskRef.current !== task) {
        throw new Error("The page was left");
      }
      savingRef.current = true;
      return received;
    },
    stopSaving: () => {
      savingRef.current = false;
    },
    problem: () => latestRef.current?.problem ?? null,
  };
}
