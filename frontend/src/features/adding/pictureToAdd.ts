import {
  requestPicture,
  requestPreview,
  sendPicture,
  type PictureSending,
  type ReceivedPicture,
} from "./api";
import type { ToldDetails } from "@/lib/completeArtwork";
import type { Language } from "@/lib/language/language";
import { loadPicture } from "@/features/adding/arriving/loadPicture";
import { tiffSize } from "@/features/adding/arriving/tiffSize";
import type { Size } from "@/features/adding/crop/geometry";
import { earlyFormat } from "./fileFormat";
import type { KnownPicture } from "@/features/adding/known/known";
import { patiently } from "@/features/adding/sending/patience";
import { refusedCode } from "@/features/adding/sending/refusals";
import {
  problemOf,
  tooLarge,
  unreadable,
  type PictureProblem,
} from "./problems";

/** A picture that the browser can show, with its size as it is seen. */
export interface ShownPicture {
  src: string;
  width: number;
  height: number;
  /** It is the preview that the server made, and not the file itself. */
  isPreview: boolean;
}

export interface PictureToAdd {
  /** Only its name is known once the page went away since it was chosen. */
  file: Pick<File, "name">;
  chosenAt: number;
  /** That in which its form was opened, which it keeps. */
  language: Language;
  /** What the server calls it. Null until all of it arrived. */
  id: string | null;
  /** What it tells about the work. Null until all of it arrived. */
  details: ToldDetails | null;
  /** The work that is the very same file. Null too while nobody told yet. */
  known: KnownPicture | null;
  /** The rest is known by then too. It is an animation. */
  moves: boolean;
  /** It tells when and where the photo was taken. */
  hasDate: boolean;
  hasPlace: boolean;
  /** Until the server's preview is there, browsers may show it on its side. */
  mayLieOnItsSide: boolean;
  /** As it is seen, which may be known before it can be shown. Null until then. */
  size: Size | null;
  /** Null until the browser can show it, or when Artwall does not take it. */
  shown: ShownPicture | null;
  /** The browser cannot show the file itself, so it waits for the server's preview. */
  needsPreview: boolean;
  isTiff: boolean;
  /** How much of it is sent, from 0 to 1. */
  sent: number;
  /** Artwall did not answer, and the page is about to try again by itself. */
  retrying: boolean;
  problem: PictureProblem | null;
}

export interface PictureTask {
  /** What the server knows about it, once all of it arrived there. Fails once there is
   * a problem. */
  arrival: () => Promise<ReceivedPicture>;
  /** Send it again after a problem that is not about the file. */
  tryAgain: () => void;
  /** The server does not have it any more, so send it again if the file is here. */
  lost: () => void;
  /** Ask again what the server knows about it. */
  lookAgain: () => Promise<void>;
  /** Stop, and have nothing stay here, nor on the server unless told otherwise. */
  drop: (staysThere: boolean) => void;
}

/** What is known of a picture once all of it arrived. */
export function arrivedFacts(received: ReceivedPicture) {
  return {
    id: received.id,
    details: received.details,
    known: received.known,
    moves: received.moves,
    hasDate: received.has_date,
    hasPlace: received.has_place,
    mayLieOnItsSide: received.needs_preview,
    size: { width: received.width, height: received.height },
  };
}

/**
 * Show a chosen file and send it to the server meanwhile. It is shown from the device
 * where the browser can, which is asked by trying, and else from the server's preview.
 */
export function startPicture(
  file: File,
  language: Language,
  tell: (picture: PictureToAdd) => void,
): PictureTask {
  let latest: PictureToAdd = {
    file,
    chosenAt: Date.now(),
    language,
    id: null,
    details: null,
    known: null,
    moves: false,
    hasDate: false,
    hasPlace: false,
    mayLieOnItsSide: false,
    size: null,
    shown: null,
    needsPreview: false,
    isTiff: false,
    sent: 0,
    retrying: false,
    problem: tooLarge(file),
  };
  const dropping = new AbortController();
  // Another one each time that it is sent, so that nothing of the last time goes on.
  let turn = new AbortController();
  let sending: PictureSending | null = null;
  let arrival: Promise<ReceivedPicture> | null = null;
  const addresses: string[] = [];
  const show = (content: Blob, isPreview: boolean) => {
    const src = URL.createObjectURL(content);
    addresses.push(src);
    return loadPicture(src, isPreview, (size) => {
      // What the server tells is right for every picture.
      if (!latest.size) {
        change({ size });
      }
    });
  };
  let own: Promise<ShownPicture | null> = Promise.resolve(null);

  const change = (changes: Partial<PictureToAdd>) => {
    if (!dropping.signal.aborted) {
      latest = { ...latest, ...changes };
      tell(latest);
    }
  };

  const fail = (error: unknown) => {
    const problem = problemOf(error, file);
    change({
      problem,
      retrying: false,
      shown: problem.about === "file" ? null : latest.shown,
    });
  };
  const pausing = () => change({ retrying: true });

  const sendOnce = () => {
    const attempt = sendPicture(file, language, (sent) =>
      // Something is sent again, so Artwall can be reached.
      change({ sent, ...(sent > 0 && { retrying: false }) }),
    );
    sending = attempt;
    return attempt.received;
  };

  const arrive = async (signal: AbortSignal) => {
    try {
      const received = await patiently(sendOnce, pausing, signal);
      change({ ...arrivedFacts(received), retrying: false });
      return received;
    } catch (error: unknown) {
      if (!signal.aborted) {
        // Before whoever waits for it hears of it.
        fail(error);
      }
      throw error;
    }
  };

  const showArrived = async (received: ReceivedPicture, signal: AbortSignal) => {
    if (latest.shown?.isPreview) {
      return; // Of the same file, before it was sent again.
    }
    try {
      let shown = received.needs_preview ? null : await own;
      if (!shown) {
        const preview = await patiently(
          () => requestPreview(received.id),
          pausing,
          signal,
        );
        signal.throwIfAborted();
        shown = await show(preview, true);
      }
      const { width, height } = received;
      change({ shown: { ...shown, width, height }, retrying: false });
    } catch (error: unknown) {
      // Gone, but it can be seen: it was saved meanwhile, or saving sends it again.
      const isNoMatter = refusedCode(error) === "picture-gone" && latest.shown;
      if (!signal.aborted && !isNoMatter) {
        fail(error);
      }
    }
  };

  const send = () => {
    turn.abort();
    turn = new AbortController();
    const { signal } = turn;
    arrival = arrive(signal);
    arrival.then(
      (received) => showArrived(received, signal),
      () => undefined,
    );
  };

  const sendAgain = () => {
    // It may have arrived, and only its preview did not.
    sending?.drop();
    change({ problem: null, id: null, sent: 0 });
    send();
  };

  const start = async () => {
    // A file that cannot be read does not arrive either, which is told then.
    const format = await earlyFormat(file).catch(() => null);
    if (dropping.signal.aborted) {
      return;
    }
    if (format === "HEIC" || format === "AVIF") {
      change({ problem: unreadable(format) });
      return;
    }
    change({ isTiff: format === "TIFF" });
    own = show(file, false).catch(() => null);
    send();
    const shown = await own;
    if (shown) {
      if (latest.problem?.about !== "file") {
        change({ shown });
      }
      return;
    }
    const size = format === "TIFF" ? await tiffSize(file) : null;
    if (latest.problem?.about !== "file") {
      change({ needsPreview: true, size: latest.size ?? size });
    }
  };

  tell(latest);
  if (!latest.problem) {
    void start();
  }

  return {
    arrival: async () => {
      if (!arrival) {
        throw new Error("The picture is not sent");
      }
      return arrival;
    },
    tryAgain: sendAgain,
    lost: sendAgain,
    lookAgain: async () => {
      const { signal } = turn;
      if (latest.id === null) {
        return;
      }
      const received = await requestPicture(latest.id, language);
      if (!signal.aborted) {
        arrival = Promise.resolve(received);
        change(arrivedFacts(received));
      }
    },
    drop: (staysThere) => {
      dropping.abort();
      turn.abort();
      if (!staysThere) {
        sending?.drop();
      }
      addresses.forEach((address) => URL.revokeObjectURL(address));
    },
  };
}
