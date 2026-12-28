import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ScreenView } from "@/components/FramedPicture";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import type { Frame } from "@/lib/framesApi";
import {
  frameProblem,
  frameProblemCode,
  type FrameProblem,
} from "@/lib/frameWords";
import type { ToldCode } from "@/lib/language/codes/list";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import { inPlainWords } from "@/lib/told";
import { sendArtwork, type MatColor, type MatType } from "./api";
import { messages } from "./messages";
import { useSender, type LoadedSender } from "./useSender";

/** Shown for a mat whose width nobody measured yet, in percent. */
export const UNKNOWN_WIDTH = 10;

/** How long the panel waits for its mats, in milliseconds. It opens in its full size
 * with them, and tells that they are loading when they take longer. */
const MATS_WAIT = 250;

/** The IDs of what the user picked. */
interface PickedMat {
  /** Null for "None". */
  type: string | null;
  color: string | null;
}

interface SendState {
  artworkId: string;
  /** The panel waits for its mats first, and then for the move that opens it. */
  panel: "closed" | "waiting" | "opening" | "open";
  /** Null until the user picks something. Until then, the mat is the server's start. */
  picked: PickedMat | null;
  /** The send that is under way. It keeps its Frame when another one is chosen. */
  attempt: { number: number; frame: Frame } | null;
  /** Why the last send did not work, and where to. */
  failure: { error: Error; frame: Frame } | null;
  /** What came of the last send. */
  sent: ToldCode | null;
  /** What was sent with a mat stays on view, until something else happens. */
  sentScreen: ScreenView | null;
}

function untouched(artworkId: string): SendState {
  return {
    artworkId,
    panel: "closed",
    picked: null,
    attempt: null,
    failure: null,
    sent: null,
    sentScreen: null,
  };
}

export interface Sending extends Omit<LoadedSender, "error"> {
  /** Why the mats are not known, in words. */
  error: string | null;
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
  sendProblem: (FrameProblem & { code: string | null }) | null;
  /** The same in words, also about a Frame that was the favorite before. */
  failedMessage: string | null;
  /** What came of the last send, in words. */
  sentMessage: string | null;
  /** Whether the TV listed no mats, or has not told them yet. */
  matsNote: "none" | "unknown" | null;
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
 *
 * Only what the user picked is kept in the state. The mat that is shown comes from
 * the server's start when the user has picked nothing, and from the user's pick
 * otherwise, so that a start that arrives late or for another Frame takes its place.
 */
export function useSending({
  artworkId,
  frames,
  editing,
  move,
}: SendingOptions): Sending {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages);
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
    artworkId,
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
            ? {
                ...latest,
                panel: "open",
                failure: null,
                sent: null,
                sentScreen: null,
              }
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

  const chosen: PickedMat | null = state.picked ?? sender?.start_mat ?? null;
  const matType = sender?.mat_types.find(({ id }) => id === chosen?.type);
  const matColor =
    sender?.mat_colors.find(({ id }) => id === chosen?.color) ??
    sender?.mat_colors[0];
  const mat = matType && matColor ? { type: matType, color: matColor } : null;
  const screen: ScreenView = {
    matWidth: mat ? (mat.type.width_percent ?? UNKNOWN_WIDTH) : 0,
    color: mat?.color.value ?? null,
  };

  // What the TV said about its mats, for the note in the panel.
  const matsNote: "none" | "unknown" | null =
    sender && frame && sender.mats_status !== "listed"
      ? sender.mats_status
      : null;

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
      const close = () =>
        finish({
          panel: "closed",
          sent: message,
          sentScreen: mat && screen,
        });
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
        failure: { error: asError(reason), frame },
      });
    } finally {
      // What the Frames show, and whether they answer, may be different now.
      frames.reload();
    }
  };

  const failed = failure && {
    ...frameProblem(failure.error, shared),
    code: frameProblemCode(failure.error),
  };
  return {
    ...loaded,
    error:
      loaded.error && words.panel.matsNotLoaded(reasonOf(loaded.error, shared)),
    open,
    frame,
    matType,
    matColor,
    matsNote,
    screen: open ? screen : (state.sentScreen ?? undefined),
    pending,
    sendProblem:
      failure && failure.frame.id === frame?.id ? failed : null,
    failedMessage:
      failure &&
      failed &&
      words.notSent(failure.frame.name, failed.title, failed.advice),
    sentMessage: state.sent && inPlainWords(state.sent, shared),
    start: () => {
      if (state.panel === "closed") {
        // The start may be another one since, by a send from here or elsewhere.
        loaded.retry();
        const goesOn = pending || (failure && failure.frame.id === frame?.id);
        change({ panel: "waiting", picked: goesOn ? state.picked : null });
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
                picked: latest.attempt ? latest.picked : null,
                failure: null,
              }
            : latest,
        ),
      ),
    chooseType: (id) =>
      change({
        picked: {
          type: id,
          color: (mat ? mat.color.id : sender?.remembered_mat?.color) ?? null,
        },
      }),
    chooseColor: (id) =>
      change({
        picked: {
          type:
            matType?.id ??
            sender?.remembered_mat?.type ??
            sender?.default_mat_type ??
            null,
          color: id,
        },
      }),
    send: () => void send(),
    forgetSent: () =>
      setState((latest) => ({
        ...latest,
        sent: null,
        sentScreen: null,
        failure: null,
        // Another Frame has a start of its own.
        picked: latest.attempt ? latest.picked : null,
      })),
  };
}
