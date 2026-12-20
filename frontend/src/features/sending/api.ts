import {
  errorMessage,
  isFiniteNumber,
  isNullableString,
  isRecord,
  RequestError,
  requestValidated,
} from "@/lib/api";

export interface MatType {
  id: string;
  name: string;
  /** Of the screen's width at both sides, and of its height above and below. */
  width_percent: number;
}

export interface MatColor {
  id: string;
  name: string;
  /** As #rrggbb. */
  value: string;
}

/** Where artwork is sent to, and the mats to choose from there. */
export interface Sender {
  /** The name of the Frame, if it has one. */
  target: string | null;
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
    isFiniteNumber(value.width_percent) &&
    value.width_percent >= 0 &&
    value.width_percent < 50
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
    isNullableString(value.target) &&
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

/** Why sending did not work, in the sender's own words where it has them. */
export function senderReason(error: unknown): string {
  return (error instanceof RequestError && error.reason) || errorMessage(error);
}

export function requestSender(options?: RequestInit): Promise<Sender> {
  return requestValidated("/api/sender", options, isSender);
}

export function sendArtwork(artworkId: string, mat: Mat): Promise<SendResult> {
  return requestValidated(
    `/api/art/${encodeURIComponent(artworkId)}/send`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mat }),
    },
    isSendResult,
  );
}
