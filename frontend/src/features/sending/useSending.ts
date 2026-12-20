import { useRef, useState } from "react";
import type { ScreenView } from "@/components/FramedPicture";
import {
  sendArtwork,
  senderReason,
  type MatColor,
  type MatType,
} from "./api";
import { useSender, type LoadedSender } from "./useSender";

interface SendState {
  artworkId: string;
  open: boolean;
  matTypeId: string | null;
  /** Kept while there is no mat, for the next one. */
  matColorId: string | null;
  /** The send that is under way. */
  attempt: number | null;
  error: string | null;
  /** What came of the last send. */
  sentMessage: string | null;
}

function untouched(artworkId: string): SendState {
  return {
    artworkId,
    open: false,
    matTypeId: null,
    matColorId: null,
    attempt: null,
    error: null,
    sentMessage: null,
  };
}

export interface Sending extends LoadedSender {
  open: boolean;
  /** Undefined for no mat. */
  matType: MatType | undefined;
  matColor: MatColor | undefined;
  /** How the Frame shows the artwork. Undefined while it hangs as itself. */
  screen: ScreenView | undefined;
  pending: boolean;
  sendError: string | null;
  sentMessage: string | null;
  start: () => void;
  cancel: () => void;
  chooseType: (id: string | null) => void;
  chooseColor: (id: string) => void;
  send: () => void;
}

/**
 * Choose a mat for an artwork and send it. Another artwork starts over. A send
 * that is under way keeps its mat and goes on when the panel closes, and then still
 * tells its result.
 */
export function useSending(artworkId: string): Sending {
  const [kept, setState] = useState(() => untouched(artworkId));
  let state = kept;
  if (state.artworkId !== artworkId) {
    state = untouched(artworkId);
    setState(state);
  }
  const pending = state.attempt !== null;
  const attemptsRef = useRef(0);
  const loaded = useSender(state.open);
  const { sender } = loaded;
  const change = (changes: Partial<SendState>) =>
    setState((latest) => ({ ...latest, ...changes }));

  const matType = sender?.mat_types.find(({ id }) => id === state.matTypeId);
  const matColor =
    sender?.mat_colors.find(({ id }) => id === state.matColorId) ??
    sender?.mat_colors[0];
  const defaultType =
    sender?.mat_types.find(({ id }) => id === sender.default_mat_type) ??
    sender?.mat_types[0];
  const mat = matType && matColor ? { type: matType, color: matColor } : null;

  const send = async () => {
    if (pending || !sender) {
      return;
    }
    attemptsRef.current += 1;
    const attempt = attemptsRef.current;
    // It may be about an artwork that the page has moved on from.
    const finish = (changes: Partial<SendState>) =>
      setState((latest) =>
        latest.attempt === attempt
          ? { ...latest, ...changes, attempt: null }
          : latest,
      );
    change({ attempt, error: null });
    try {
      const { message } = await sendArtwork(
        artworkId,
        mat && { type: mat.type.id, color: mat.color.id },
      );
      finish({ open: false, sentMessage: message });
    } catch (reason: unknown) {
      finish({
        error: `The artwork could not be sent. Try again. ${senderReason(reason)}`,
      });
    }
  };

  return {
    ...loaded,
    open: state.open,
    matType,
    matColor,
    // What was sent with a mat stays on view, until something else happens.
    screen:
      state.open || (mat && state.sentMessage)
        ? {
            matWidth: mat?.type.width_percent ?? 0,
            color: mat?.color.value ?? null,
          }
        : undefined,
    pending,
    sendError: state.error,
    sentMessage: state.sentMessage,
    start: () => change({ open: true, error: null, sentMessage: null }),
    cancel: () =>
      change({
        open: false,
        matTypeId: pending ? state.matTypeId : null,
        error: null,
      }),
    chooseType: (id) => change({ matTypeId: id }),
    chooseColor: (id) =>
      change({
        matColorId: id,
        matTypeId: (matType ?? defaultType)?.id ?? null,
      }),
    send: () => void send(),
  };
}
