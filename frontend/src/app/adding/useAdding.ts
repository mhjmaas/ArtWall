import { useEffect, useRef, useState } from "react";
import { checkKept, hasKept } from "@/features/adding/leaving/keptPicture";
import { useWriteCheck } from "@/features/adding/read-only/useWriteCheck";
import type { StartAdding } from "@/features/adding/useFilePicker";
import {
  usePictureToAdd,
  type ChosenPicture,
} from "@/features/adding/usePictureToAdd";
import type { useNavigation } from "@/app/useNavigation";

/** Adding has stopped before its first step, because Artwall can only read. */
export interface StoppedAdding {
  /** Look again, and go on when Artwall can write now. Tells whether the choice of a
   * file is what comes next. Fails when Artwall does not answer. */
  tryAgain: () => Promise<boolean>;
  /** Go on with this file later. */
  hold: (file: File) => void;
}

/** What to go on with once Artwall can write. */
interface Stopped {
  /** Null when no file was chosen or dropped yet. */
  file: File | null;
}

interface Adding {
  toAdd: ChosenPicture;
  /** The way in from the wall and from a work that was added. */
  addPicture: StartAdding;
  /** The same way in from elsewhere: with what opens the page, and what has to work
   * before that. */
  addPictureFrom: (
    open: () => void,
    before?: () => Promise<boolean>,
  ) => StartAdding;
  /** Take a file that was dropped on the wall. */
  dropOnWall: (file: File) => void;
  stopped: StoppedAdding | null;
  /** A file was dropped, and waits for the answer about the picture from before. */
  hasDropped: boolean;
}

/** The picture that is being added, with the ways to its page and away from it. */
export function useAdding(
  navigation: ReturnType<typeof useNavigation>,
  atWall: boolean,
  /** The first-time setup shows, which offers adding too. */
  inFirstSetup: boolean,
): Adding {
  const canStart = atWall || inFirstSetup;
  const { adding } = navigation.view;
  const writeCheck = useWriteCheck(canStart);
  const [stoppedWith, setStoppedWith] = useState<Stopped | null>(null);
  const stoppedRef = useRef(stoppedWith);
  const stop = (stopped: Stopped | null) => {
    stoppedRef.current = stopped;
    setStoppedWith(stopped);
  };
  const [dropped, setDropped] = useState<File | null>(null);
  const toAdd = usePictureToAdd(adding && !stoppedWith);
  const isEmpty =
    adding && !stoppedWith && !toAdd.picture && toAdd.search === "nothing";
  useEffect(() => {
    if (isEmpty) {
      navigation.leaveAdding();
    }
  }, [isEmpty]);
  useEffect(() => {
    if (canStart) {
      void checkKept();
    }
  }, [canStart]);
  useEffect(() => {
    if (!adding) {
      stop(null);
      setDropped(null);
    }
  }, [adding]);

  // There is no picture from before after all, or the user dropped that one.
  const isFree = adding && !toAdd.picture && toAdd.search === "choosing";
  useEffect(() => {
    if (isFree && dropped) {
      setDropped(null);
      toAdd.choose(dropped);
    }
  }, [isFree, dropped]);

  /** Go on with a picture from before, or with a file. False when there is neither. */
  const goOn = (file: File | null) => {
    if (hasKept()) {
      setDropped(file);
      toAdd.pressed();
      return true;
    }
    if (file) {
      toAdd.choose(file);
    }
    return file !== null;
  };
  const start = (file: File | null, open = navigation.openAdding) => {
    if (writeCheck.isReadOnly()) {
      stop({ file });
    } else if (!goOn(file)) {
      return;
    }
    open();
  };
  const addPictureFrom: Adding["addPictureFrom"] = (open, before) => {
    const go = async (file: File | null) => {
      if (!before || (await before())) {
        start(file, open);
      }
    };
    return {
      choose: (file) => void go(file),
      opensPage: () => {
        const opens = writeCheck.isReadOnly() || hasKept();
        if (opens) {
          void go(null);
        }
        return opens;
      },
    };
  };

  // A drop can wait for the answer, unlike a press. The wall may be left meanwhile, or
  // the next file be dropped.
  const latestRef = useRef({ atWall, start });
  latestRef.current = { atWall, start };
  const lastDropRef = useRef<File | null>(null);
  const dropOnWall = async (file: File) => {
    lastDropRef.current = file;
    await writeCheck.lookBriefly();
    const latest = latestRef.current;
    if (latest.atWall && lastDropRef.current === file) {
      lastDropRef.current = null;
      latest.start(file);
    }
  };

  const { offer } = toAdd;
  return {
    toAdd: {
      ...toAdd,
      offer: offer && {
        ...offer,
        goOn: () => {
          setDropped(null);
          offer.goOn();
        },
      },
    },
    addPicture: addPictureFrom(navigation.openAdding),
    addPictureFrom,
    dropOnWall: (file) => void dropOnWall(file),
    stopped: stoppedWith && {
      tryAgain: async () => {
        const isReadOnly = await writeCheck.look();
        const latest = stoppedRef.current;
        if (isReadOnly || !latest) {
          return false;
        }
        stop(null);
        if (goOn(latest.file)) {
          return false;
        }
        toAdd.pressed();
        return true;
      },
      hold: (file) => stop({ file }),
    },
    hasDropped: dropped !== null,
  };
}
