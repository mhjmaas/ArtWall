/** The user's keys of WikiArt, which only the Artwall server keeps. */

import { requestValidated } from "@/lib/api";
import { isRecord } from "@/lib/guards";
import { inPlainWords, isTold, type Told } from "@/lib/told";
import { isSource, type Source } from "./api";

export const WIKIART_ID = "wikiart";
/** Where WikiArt shows a user their keys, once they signed in. */
export const KEYS_PAGE = "https://www.wikiart.org/en/App/GetApi/GetKeys";
const ADDRESS = `/api/sources/${WIKIART_ID}/codes`;

export interface Codes {
  access_code: string;
  secret_code: string;
}

const RESULTS = ["accepted", "refused", "unknown"] as const;

export interface CodesCheck {
  /** Unknown when WikiArt did not tell, and the message says why. */
  result: (typeof RESULTS)[number];
  message: string;
  /** WikiArt as it is stored now. */
  source: Source;
}

function isAnswer(
  value: unknown,
): value is { result: CodesCheck["result"]; message: Told; source: Source } {
  return (
    isRecord(value) &&
    RESULTS.some((result) => result === value.result) &&
    isTold(value.message) &&
    isSource(value.source)
  );
}

/** Have WikiArt check the keys. Those that work are stored, and switch it on. */
export async function checkCodes(codes: Codes): Promise<CodesCheck> {
  const answer = await requestValidated(
    ADDRESS,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(codes),
    },
    isAnswer,
  );
  return { ...answer, message: inPlainWords(answer.message) };
}

/** Remove the stored keys, which switches WikiArt off. */
export function removeCodes(): Promise<Source> {
  return requestValidated(ADDRESS, { method: "DELETE" }, isSource);
}
