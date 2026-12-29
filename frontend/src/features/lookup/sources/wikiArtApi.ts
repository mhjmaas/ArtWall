/** The user's keys of WikiArt, which only the Artwall server keeps. */

import { requestValidated } from "@/lib/api";
import { isRecord } from "@/lib/guards";
import { isTold, type Told } from "@/lib/told";
import { isSource, type Source } from "./api";

export const WIKIART_ID = "wikiart";
/** Where WikiArt shows a user their keys, once they signed in. */
export const KEYS_PAGE = "https://www.wikiart.org/en/App/GetApi/GetKeys";
const ADDRESS = `/api/sources/${WIKIART_ID}/codes`;

export interface Codes {
  access_code: string;
  secret_code: string;
}

const RESULTS = ["accepted", "refused"] as const;

export type CodesCheck = (
  | { result: (typeof RESULTS)[number] }
  /** WikiArt did not tell, and the message says why. */
  | { result: "unknown"; message: Told }
) & {
  /** WikiArt as it is stored now. */
  source: Source;
};

function isAnswer(value: unknown): value is CodesCheck {
  return (
    isRecord(value) &&
    (value.result === "unknown"
      ? isTold(value.message)
      : RESULTS.some((result) => result === value.result)) &&
    isSource(value.source)
  );
}

/** Have WikiArt check the keys. Those that work are stored, and switch it on. */
export function checkCodes(codes: Codes): Promise<CodesCheck> {
  return requestValidated(
    ADDRESS,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(codes),
    },
    isAnswer,
  );
}

/** Remove the stored keys, which switches WikiArt off. */
export function removeCodes(): Promise<Source> {
  return requestValidated(ADDRESS, { method: "DELETE" }, isSource);
}
