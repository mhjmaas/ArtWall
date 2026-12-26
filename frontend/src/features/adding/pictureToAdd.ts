import {
  requestPreview,
  sendPicture,
  type PictureSending,
  type ReceivedPicture,
} from "./api";
import type { ToldDetails } from "@/lib/completeArtwork";
import { earlyFormat } from "./fileFormat";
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
  file: File;
  /** What the server calls it. Null until all of it arrived. */
  id: string | null;
  /** What it tells about the work. Null until all of it arrived. */
  details: ToldDetails | null;
  /** The rest is known by then too. It is an animation. */
  moves: boolean;
  /** It tells when and where the photo was taken. */
  hasDate: boolean;
  hasPlace: boolean;
  /** Null until the browser can show it, or when Artwall does not take it. */
  shown: ShownPicture | null;
  /** The browser cannot show the file itself, so it waits for the server's preview. */
  needsPreview: boolean;
  isTiff: boolean;
  /** How much of it is sent, from 0 to 1. */
  sent: number;
  problem: PictureProblem | null;
}

export interface PictureTask {
  /** What the server knows about it, once all of it arrived there. */
  arrival: () => Promise<ReceivedPicture>;
  /** Send it again after a problem that is not about the file. */
  tryAgain: () => void;
  /** Stop, and have nothing stay here, nor on the server unless that saves it now. */
  drop: (isBeingSaved: boolean) => void;
}

/** Load a picture, which fails when the browser cannot show it. */
function load(src: string, isPreview: boolean): Promise<ShownPicture> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () =>
      resolve({
        src,
        width: image.naturalWidth,
        height: image.naturalHeight,
        isPreview,
      });
    image.onerror = () => reject(new Error("This picture cannot be shown"));
    image.src = src;
  });
}

/**
 * Show a chosen file and send it to the server meanwhile. It is shown from the device
 * where the browser can, which is asked by trying, and else from the server's preview.
 */
export function startPicture(
  file: File,
  tell: (picture: PictureToAdd) => void,
): PictureTask {
  let latest: PictureToAdd = {
    file,
    id: null,
    details: null,
    moves: false,
    hasDate: false,
    hasPlace: false,
    shown: null,
    needsPreview: false,
    isTiff: false,
    sent: 0,
    problem: tooLarge(file),
  };
  let dropped = false;
  let sending: PictureSending | null = null;
  const addresses: string[] = [];
  const show = (content: Blob, isPreview: boolean) => {
    const src = URL.createObjectURL(content);
    addresses.push(src);
    return load(src, isPreview);
  };
  let own: Promise<ShownPicture | null> = Promise.resolve(null);

  const change = (changes: Partial<PictureToAdd>) => {
    if (!dropped) {
      latest = { ...latest, ...changes };
      tell(latest);
    }
  };

  const send = async () => {
    const attempt = sendPicture(file, (sent) => change({ sent }));
    sending = attempt;
    try {
      const received = await attempt.received;
      const { id, details, width, height } = received;
      change({
        id,
        details,
        moves: received.moves,
        hasDate: received.has_date,
        hasPlace: received.has_place,
      });
      let shown = received.needs_preview ? null : await own;
      if (!shown && !dropped) {
        const preview = await requestPreview(id);
        shown = dropped ? null : await show(preview, true);
      }
      if (shown) {
        change({ shown: { ...shown, width, height } });
      }
    } catch (error: unknown) {
      const problem = problemOf(error, file);
      change({ problem, shown: problem.aboutFile ? null : latest.shown });
    }
  };

  const start = async () => {
    // A file that cannot be read does not arrive either, which is told then.
    const format = await earlyFormat(file).catch(() => null);
    if (dropped) {
      return;
    }
    if (format === "HEIC" || format === "AVIF") {
      change({ problem: unreadable(format) });
      return;
    }
    change({ isTiff: format === "TIFF" });
    own = show(file, false).catch(() => null);
    void send();
    const shown = await own;
    if (!latest.problem?.aboutFile) {
      change(shown ? { shown } : { needsPreview: true });
    }
  };

  tell(latest);
  if (!latest.problem) {
    void start();
  }

  return {
    arrival: async () => {
      if (!sending) {
        throw new Error("The picture is not sent");
      }
      return sending.received;
    },
    tryAgain: () => {
      // It may have arrived, and only its preview did not.
      sending?.drop();
      change({ problem: null, id: null, sent: 0 });
      void send();
    },
    drop: (isBeingSaved) => {
      dropped = true;
      if (!isBeingSaved) {
        sending?.drop();
      }
      addresses.forEach((address) => URL.revokeObjectURL(address));
    },
  };
}
