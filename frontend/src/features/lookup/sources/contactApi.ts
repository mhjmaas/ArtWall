/** The contact address that some sources receive, which the Artwall server keeps. */

import { requestValidated } from "@/lib/api";
import { isRecord } from "@/lib/guards";

const ADDRESS = "/api/lookup/contact";

function isContact(value: unknown): value is { address: string | null } {
  return (
    isRecord(value) &&
    (value.address === null || typeof value.address === "string")
  );
}

/** The contact address that some sources receive. Null when there is none. */
export async function requestContact(signal: AbortSignal): Promise<string | null> {
  const { address } = await requestValidated(
    ADDRESS,
    { signal },
    isContact,
  );
  return address;
}

/** Store the contact address, or remove it when it is empty. */
export async function saveContact(address: string): Promise<string | null> {
  const saved = await requestValidated(
    ADDRESS,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ address }),
    },
    isContact,
  );
  return saved.address;
}
