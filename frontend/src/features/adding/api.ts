import { requestResponse, requestValidated } from "@/lib/api";
import {
  isFiniteNumber,
  isNullableNumber,
  isNullableString,
  isRecord,
  isStringArray,
} from "@/lib/guards";
import type { Language } from "@/lib/language/language";
import { RequestError } from "@/lib/requestErrors";
import type { ToldDetails } from "@/lib/completeArtwork";
import { isKnownPicture, type KnownPicture } from "@/features/adding/known/known";
import { toAddress } from "@/lib/navigation/addressText";
import { requestAddress } from "@/lib/navigation/prefix";

export const ADDRESS = "/api/pictures-to-add";

/** What the server knows about a picture that it received. */
export interface ReceivedPicture {
  id: string;
  /** What the file was called on the user's device. */
  name: string;
  details: ToldDetails;
  /** The work that is the very same file. Null for a new picture. */
  known: KnownPicture | null;
  /** Browsers may show it on its side. */
  needs_preview: boolean;
  /** It is an animation. */
  moves: boolean;
  /** It tells when and where the photo was taken. */
  has_date: boolean;
  has_place: boolean;
  /** As it is seen, upright. */
  width: number;
  height: number;
}

function isToldDetails(value: unknown): value is ToldDetails {
  return (
    isRecord(value) &&
    isNullableString(value.title) &&
    isNullableString(value.artist) &&
    isNullableNumber(value.year) &&
    isStringArray(value.tags)
  );
}

function isReceivedPicture(value: unknown): value is ReceivedPicture {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.name === "string" &&
    isToldDetails(value.details) &&
    (value.known === null || isKnownPicture(value.known)) &&
    typeof value.needs_preview === "boolean" &&
    typeof value.moves === "boolean" &&
    typeof value.has_date === "boolean" &&
    typeof value.has_place === "boolean" &&
    isFiniteNumber(value.width) &&
    value.width > 0 &&
    isFiniteNumber(value.height) &&
    value.height > 0
  );
}

/** Ask whether Artwall can only read the art folder, which it finds out by trying. */
export async function requestIsReadOnly(): Promise<boolean> {
  const answer = await requestValidated(
    `${ADDRESS}/art-folder`,
    undefined,
    (value: unknown): value is { read_only: boolean } =>
      isRecord(value) && typeof value.read_only === "boolean",
  );
  return answer.read_only;
}

/** Ask again about a picture that arrived, for a form in this language. Asking keeps it
 * there for another day. */
export function requestPicture(
  id: string,
  language: Language,
): Promise<ReceivedPicture> {
  return requestValidated(
    `${ADDRESS}/${id}?language=${language}`,
    undefined,
    isReceivedPicture,
  );
}

/** Get a picture as every browser shows it. */
export async function requestPreview(id: string): Promise<Blob> {
  const response = await requestResponse(`${ADDRESS}/${id}/preview`);
  return response.blob();
}

/** Remove a picture from the server. One that stays by accident goes after a day. */
export function dropPicture(id: string): void {
  // The page may go away at the same time.
  requestResponse(`${ADDRESS}/${id}`, {
    method: "DELETE",
    keepalive: true,
  }).catch(() => undefined);
}

function parsed(text: string): unknown {
  try {
    return JSON.parse(text) as unknown;
  } catch {
    // Something between here and Artwall may answer with a page of its own.
    return null;
  }
}

/** A browser tells how much is sent only every 100ms or so. */
const TOLD_LATE_MS = 250;

/** A connection can also go away without a word. Then nothing more is sent. */
const STALLED_MS = 30_000;

export interface PictureSending {
  /** Fails with a RequestError, or with another error when no answer came. */
  received: Promise<ReceivedPicture>;
  /** Stop, and have nothing stay on the server. */
  drop: () => void;
}

/**
 * Send a file as the body of one request, which Home Assistant passes on as a stream.
 * Only XMLHttpRequest tells how much of it is sent, as a share from 0 to 1.
 */
export function sendPicture(
  file: File,
  /** That of the form. */
  language: Language,
  onSent: (share: number) => void,
): PictureSending {
  const request = new XMLHttpRequest();
  let allSent = false;
  let dropped = false;
  const dropReceived = () =>
    void received.then(
      ({ id }) => dropPicture(id),
      () => undefined,
    );
  const received = new Promise<ReceivedPicture>((resolve, reject) => {
    request.open(
      "POST",
      requestAddress(
        `${ADDRESS}?name=${toAddress(file.name)}&language=${language}`,
      ),
    );
    request.setRequestHeader("Content-Type", "application/octet-stream");
    let stalled = 0;
    const watch = () => {
      window.clearTimeout(stalled);
      stalled = window.setTimeout(() => request.abort(), STALLED_MS);
    };
    request.upload.onprogress = ({ loaded, total }) => {
      watch();
      onSent(total > 0 ? loaded / total : 0);
    };
    // Reading a large picture then takes Artwall as long as it takes.
    request.upload.onloadend = () => window.clearTimeout(stalled);
    request.upload.onload = () => {
      allSent = true;
      onSent(1);
      if (dropped) {
        dropReceived();
      }
    };
    request.onerror = () => reject(new Error("No answer"));
    request.onabort = () => reject(new Error("No answer"));
    request.onload = () => {
      const answer = parsed(request.responseText);
      if (request.status < 200 || request.status >= 300) {
        const detail = isRecord(answer) ? answer.detail : null;
        reject(new RequestError(request.status, detail));
      } else if (isReceivedPicture(answer)) {
        resolve(answer);
      } else {
        reject(new Error("Invalid API response"));
      }
    };
    watch();
    request.send(file);
  });
  return {
    received,
    drop: () => {
      dropped = true;
      if (allSent) {
        // The server keeps it by now, or is about to, and tells its ID.
        dropReceived();
        return;
      }
      window.setTimeout(() => {
        if (!allSent) {
          request.abort();
        }
      }, TOLD_LATE_MS);
    },
  };
}
