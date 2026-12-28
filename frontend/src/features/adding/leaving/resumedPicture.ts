import {
  dropPicture,
  requestPicture,
  requestPreview,
  type ReceivedPicture,
} from "@/features/adding/api";
import {
  arrivedFacts,
  type PictureTask,
  type PictureToAdd,
} from "@/features/adding/pictureToAdd";
import { loadPicture } from "@/features/adding/arriving/loadPicture";
import { problemOf, SENT_AWAY } from "@/features/adding/problems";
import { patiently } from "@/features/adding/sending/patience";
import { isGone, type KeptPicture } from "./keptPicture";

/**
 * Go on with a picture that only the server has. The page lost the file, so it shows the
 * server's preview, and cannot send the picture again.
 */
export function resumePicture(
  received: ReceivedPicture,
  { chosenAt, language }: Pick<KeptPicture, "chosenAt" | "language">,
  tell: (picture: PictureToAdd) => void,
): PictureTask {
  let latest: PictureToAdd = {
    file: { name: received.name },
    chosenAt,
    language,
    ...arrivedFacts(received),
    shown: null,
    needsPreview: false,
    isTiff: false,
    sent: 1,
    retrying: false,
    problem: null,
  };
  const dropping = new AbortController();
  const { signal } = dropping;
  let address: string | null = null;
  let told = received;

  const change = (changes: Partial<PictureToAdd>) => {
    if (!signal.aborted) {
      latest = { ...latest, ...changes };
      tell(latest);
    }
  };

  const show = async () => {
    try {
      const preview = await patiently(
        () => requestPreview(received.id),
        () => change({ retrying: true }),
        signal,
      );
      signal.throwIfAborted();
      address = URL.createObjectURL(preview);
      const shown = await loadPicture(address, true, () => undefined);
      const { width, height } = received;
      change({ shown: { ...shown, width, height }, retrying: false });
    } catch (error: unknown) {
      const problem = isGone(error) ? SENT_AWAY : problemOf(error, null);
      change({ problem, retrying: false });
    }
  };

  tell(latest);
  void show();

  return {
    arrival: async () => {
      if (latest.problem?.about === "file") {
        throw new Error("The picture is gone");
      }
      return told;
    },
    tryAgain: () => {
      change({ problem: null });
      if (!latest.shown) {
        void show();
      }
    },
    lost: () => change({ problem: SENT_AWAY, shown: null }),
    lookAgain: async () => {
      told = await requestPicture(received.id, language);
      change(arrivedFacts(told));
    },
    drop: (staysThere) => {
      dropping.abort();
      if (!staysThere) {
        dropPicture(received.id);
      }
      if (address) {
        URL.revokeObjectURL(address);
      }
    },
  };
}
