import {
  errorMessage,
  isFiniteNumber,
  isNullableString,
  isRecord,
  RequestError,
  requestValidated,
} from "@/lib/api";
import { toAddress } from "@/lib/navigation/addressText";

export interface MatType {
  id: string;
  name: string;
  /** Of the screen's width at both sides, and of its height above and below. Null
   * when it is not known. */
  width_percent: number | null;
}

export interface MatColor {
  id: string;
  name: string;
  /** As #rrggbb. */
  value: string;
}

/** The mats to choose from. */
export interface Sender {
  mat_types: MatType[];
  mat_colors: MatColor[];
  /** The mat that a color is shown on before a type is chosen. */
  default_mat_type: string | null;
}

/** The IDs of the chosen type and color. Null is no mat. */
export type Mat = { type: string; color: string } | null;

export interface SendResult {
  /** Tells what happened, in the words of the sender. */
  message: string;
}

function isMatType(value: unknown): value is MatType {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.name === "string" &&
    (value.width_percent === null ||
      (isFiniteNumber(value.width_percent) &&
        value.width_percent >= 0 &&
        value.width_percent < 50))
  );
}

function isMatColor(value: unknown): value is MatColor {
  return (
    isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.name === "string" &&
    typeof value.value === "string" &&
    /^#[0-9a-f]{6}$/i.test(value.value)
  );
}

function isSender(value: unknown): value is Sender {
  return (
    isRecord(value) &&
    Array.isArray(value.mat_types) &&
    value.mat_types.every(isMatType) &&
    Array.isArray(value.mat_colors) &&
    value.mat_colors.every(isMatColor) &&
    isNullableString(value.default_mat_type)
  );
}

function isSendResult(value: unknown): value is SendResult {
  return isRecord(value) && typeof value.message === "string";
}

/** Why the mats are not known, in the sender's own words where it has them. */
export function senderReason(error: unknown): string {
  return (error instanceof RequestError && error.reason) || errorMessage(error);
}

/** The mats of a Frame, or a sample of them without one. */
export function requestSender(
  frameId: string | null,
  options?: RequestInit,
): Promise<Sender> {
  const frame = frameId ? `?${new URLSearchParams({ frame: frameId })}` : "";
  return requestValidated(`/api/sender${frame}`, options, isSender);
}

export function sendArtwork(
  artworkId: string,
  frameId: string,
  mat: Mat,
): Promise<SendResult> {
  return requestValidated(
    `/api/art/${toAddress(artworkId)}/send`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ frame: frameId, mat }),
    },
    isSendResult,
  );
}
