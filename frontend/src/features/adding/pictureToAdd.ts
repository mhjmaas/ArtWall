import { requestPreview, sendPicture, type PictureSending } from "./api";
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
}

export interface PictureToAdd {
  file: File;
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
  /** Send it again after a problem that is not about the file. */
  tryAgain: () => void;
  /** Stop, and have nothing stay, here or on the server. */
  drop: () => void;
}

/** Load a picture, which fails when the browser cannot show it. */
function load(src: string): Promise<ShownPicture> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () =>
      resolve({ src, width: image.naturalWidth, height: image.naturalHeight });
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
    shown: null,
    needsPreview: false,
    isTiff: false,
    sent: 0,
    problem: tooLarge(file),
  };
  let dropped = false;
  let sending: PictureSending | null = null;
  const addresses: string[] = [];
  const show = (content: Blob) => {
    const src = URL.createObjectURL(content);
    addresses.push(src);
    return load(src);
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
      const { id, format, turned, width, height } = await attempt.received;
      // Every browser turns a JPEG upright, but Chromium for one no WebP.
      let shown = turned && format !== "JPEG" ? null : await own;
      if (!shown && !dropped) {
        const preview = await requestPreview(id);
        shown = dropped ? null : await show(preview);
      }
      if (shown) {
        change({ shown: { src: shown.src, width, height } });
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
    own = show(file).catch(() => null);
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
    tryAgain: () => {
      // It may have arrived, and only its preview did not.
      sending?.drop();
      change({ problem: null, sent: 0 });
      void send();
    },
    drop: () => {
      dropped = true;
      sending?.drop();
      addresses.forEach((address) => URL.revokeObjectURL(address));
    },
  };
}
