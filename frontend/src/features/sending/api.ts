import { requestValidated } from "@/lib/api";
import { isFiniteNumber, isNullableString, isRecord } from "@/lib/guards";
import { errorMessage, RequestError } from "@/lib/requestErrors";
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
  /** Whether the TV listed its mats: "listed", "none", or "unknown". */
  mats_status: "listed" | "none" | "unknown";
  /** The mat that a work starts with. Null when there is none. */
  start_mat: Mat;
  /** The last mat sent to this Frame, with any work, for a pick while there is none. */
  remembered_mat: Mat;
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

function isMat(value: unknown): value is Mat {
  return (
    value === null ||
    (isRecord(value) &&
      typeof value.type === "string" &&
      typeof value.color === "string")
  );
}

function isSender(value: unknown): value is Sender {
  return (
    isRecord(value) &&
    Array.isArray(value.mat_types) &&
    value.mat_types.every(isMatType) &&
    Array.isArray(value.mat_colors) &&
    value.mat_colors.every(isMatColor) &&
    isNullableString(value.default_mat_type) &&
    (value.mats_status === "listed" ||
      value.mats_status === "none" ||
      value.mats_status === "unknown") &&
    isMat(value.start_mat) &&
    isMat(value.remembered_mat)
  );
}

function isSendResult(value: unknown): value is SendResult {
  return isRecord(value) && typeof value.message === "string";
}

/** Why the mats are not known, in the sender's own words where it has them. */
export function senderReason(error: unknown): string {
  return (error instanceof RequestError && error.reason) || errorMessage(error);
}

/** The mats of a Frame, or a sample of them without one. When an artwork is given,
 * the answer includes the mat that it starts with on that Frame. */
export function requestSender(
  frameId: string | null,
  artworkId?: string,
  options?: RequestInit,
): Promise<Sender> {
  const params = new URLSearchParams();
  if (frameId) params.set("frame", frameId);
  if (artworkId) params.set("artwork", toAddress(artworkId));
  const query = params.toString() ? `?${params}` : "";
  return requestValidated(`/api/sender${query}`, options, isSender);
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
