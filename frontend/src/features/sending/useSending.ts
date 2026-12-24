import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ScreenView } from "@/components/FramedPicture";
import type { Frames } from "@/hooks/useFrames";
import {
  frameProblem,
  type Frame,
  type FrameProblem,
} from "@/lib/framesApi";
import { sendArtwork, type MatColor, type MatType } from "./api";
import { useSender, type LoadedSender } from "./useSender";

/** Shown for a mat whose width nobody measured yet, in percent. */
export const UNKNOWN_WIDTH = 10;

/** How long the panel waits for its mats, in milliseconds. It opens in its full size
 * with them, and tells that they are loading when they take longer. */
const MATS_WAIT = 250;

interface SendState {
  artworkId: string;
  /** The panel waits for its mats first, and then for the move that opens it. */
  panel: "closed" | "waiting" | "opening" | "open";
  matTypeId: string | null;
  /** Kept while there is no mat, for the next one. */
  matColorId: string | null;
  /** The send that is under way. It keeps its Frame when another one is chosen. */
  attempt: { number: number; frame: Frame } | null;
  /** Why the last send did not work, and where to. */
  failure: { problem: FrameProblem; frame: Frame } | null;
  /** What came of the last send. */
  sentMessage: string | null;
}

function untouched(artworkId: string): SendState {
  return {
    artworkId,
    panel: "closed",
    matTypeId: null,
    matColorId: null,
    attempt: null,
    failure: null,
    sentMessage: null,
  };
}

export interface Sending extends LoadedSender {
  open: boolean;
  /** Where it goes. Null while no Frame is connected. */
  frame: Frame | null;
  /** Undefined for no mat. */
  matType: MatType | undefined;
  matColor: MatColor | undefined;
  /** How the Frame shows the artwork. Undefined while it hangs as itself. */
  screen: ScreenView | undefined;
  pending: boolean;
  /** Why the last send to this Frame did not work. */
  sendProblem: FrameProblem | null;
  /** The same in words, also about a Frame that was the favorite before. */
  failedMessage: string | null;
  sentMessage: string | null;
  start: () => void;
  cancel: () => void;
  chooseType: (id: string | null) => void;
  chooseColor: (id: string) => void;
  send: () => void;
  /** Forget what came of the last send, as when another Frame is chosen. */
  forgetSent: () => void;
}

interface SendingOptions {
  artworkId: string;
  frames: Frames;
  /** The form is open, so a panel that was about to open does not. */
  editing: boolean;
  /** Makes the change that opens or closes the panel, with what moves for it. */
  move: (open: boolean, change: () => void) => void;
}

/**
 * Choose a mat for an artwork and send it to the favorite Frame. Another artwork
 * starts over. A send that is under way keeps its Frame and its mat and goes on when
 * the panel closes, and then still tells its result.
 */
export function useSending({
  artworkId,
  frames,
  editing,
  move,
}: SendingOptions): Sending {
  const [kept, setState] = useState(() => untouched(artworkId));
  let state = kept;
  if (state.artworkId !== artworkId) {
    state = untouched(artworkId);
    setState(state);
  }
  const open = state.panel === "open";
  if (editing && !open && state.panel !== "closed") {
    state = { ...state, panel: "closed" };
    setState(state);
  }
  // What is on the screen now, for a send that ends later. Null once the page is left.
  const shownRef = useRef<Pick<SendingOptions, "move"> & { state: SendState }>(
    null,
  );
  useLayoutEffect(() => {
    shownRef.current = { state, move };
  });
  useLayoutEffect(
    () => () => {
      shownRef.current = null;
    },
    [],
  );
  const pending = state.attempt !== null;
  const { failure } = state;
  const frame = state.attempt?.frame ?? frames.favorite;
  const attemptsRef = useRef(0);
  const loaded = useSender(
    frame?.id ?? null,
    state.panel !== "closed" && !!frames.household,
  );
  const { sender } = loaded;
  const change = (changes: Partial<SendState>) =>
    setState((latest) => ({ ...latest, ...changes }));

  const waiting = state.panel === "waiting";
  const answered = sender !== null || loaded.error !== null;
  useEffect(() => {
    if (!waiting) {
      return;
    }
    const openPanel = () => {
      change({ panel: "opening" });
      move(true, () =>
        // The page may have moved on in the frame that this waits.
        setState((latest) =>
          latest.artworkId === artworkId && latest.panel === "opening"
            ? { ...latest, panel: "open", failure: null, sentMessage: null }
            : latest,
        ),
      );
    };
    if (answered) {
      openPanel();
      return;
    }
    const timer = window.setTimeout(openPanel, MATS_WAIT);
    return () => window.clearTimeout(timer);
  }, [waiting, answered, artworkId]);

  const matType = sender?.mat_types.find(({ id }) => id === state.matTypeId);
  const matColor =
    sender?.mat_colors.find(({ id }) => id === state.matColorId) ??
    sender?.mat_colors[0];
  const defaultType =
    sender?.mat_types.find(({ id }) => id === sender.default_mat_type) ??
    sender?.mat_types[0];
  const mat = matType && matColor ? { type: matType, color: matColor } : null;

  const send = async () => {
    if (pending || !sender || !frame) {
      return;
    }
    attemptsRef.current += 1;
    const number = attemptsRef.current;
    // It may be about an artwork that the page has moved on from.
    const finish = (changes: Partial<SendState>) =>
      setState((latest) =>
        latest.attempt?.number === number
          ? { ...latest, ...changes, attempt: null }
          : latest,
      );
    change({ attempt: { number, frame }, failure: null });
    try {
      const { message } = await sendArtwork(
        artworkId,
        frame.id,
        mat && { type: mat.type.id, color: mat.color.id },
      );
      const close = () => finish({ panel: "closed", sentMessage: message });
      const shown = shownRef.current;
      if (
        shown?.state.attempt?.number === number &&
        shown.state.panel === "open"
      ) {
        shown.move(false, close);
      } else {
        close();
      }
    } catch (reason: unknown) {
      finish({
        failure: { problem: frameProblem(reason), frame },
      });
    } finally {
      // What the Frames show, and whether they answer, may be different now.
      frames.reload();
    }
  };

  return {
    ...loaded,
    open,
    frame,
    matType,
    matColor,
    // What was sent with a mat stays on view, until something else happens.
    screen:
      open || (mat && state.sentMessage)
        ? {
            matWidth: mat ? (mat.type.width_percent ?? UNKNOWN_WIDTH) : 0,
            color: mat?.color.value ?? null,
          }
        : undefined,
    pending,
    sendProblem:
      failure && failure.frame.id === frame?.id ? failure.problem : null,
    failedMessage:
      failure &&
      `It was not sent to the ${failure.frame.name}. ${failure.problem.title}. ${failure.problem.advice}`,
    sentMessage: state.sentMessage,
    start: () => {
      if (state.panel === "closed") {
        change({ panel: "waiting" });
      }
    },
    cancel: () =>
      move(false, () =>
        // A send that has just ended closed it already.
        setState((latest) =>
          latest.panel === "open"
            ? {
                ...latest,
                panel: "closed",
                matTypeId: latest.attempt ? latest.matTypeId : null,
                failure: null,
              }
            : latest,
        ),
      ),
    chooseType: (id) => change({ matTypeId: id }),
    chooseColor: (id) =>
      change({
        matColorId: id,
        matTypeId: (matType ?? defaultType)?.id ?? null,
      }),
    send: () => void send(),
    forgetSent: () => change({ sentMessage: null, failure: null }),
  };
}
