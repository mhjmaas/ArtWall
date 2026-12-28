import { useState } from "react";
import { nameKey } from "@/lib/searchText";
import type { Told } from "@/lib/told";
import type { ListEntry, ListName } from "./api";

/** What of an entry is typed. */
export type TypedField = "name" | "description";

/** Where a change was typed. */
export interface Typed {
  text: string;
  /** Tells the fields of all lists and entries apart. */
  place: string;
  /** What the server calls the field. */
  field: string;
}

export const placeToAdd = (list: ListName) => `${list} add`;
export const placeOf = (
  list: ListName,
  { name }: ListEntry,
  field: TypedField,
) => `${list} ${field} ${nameKey(name)}`;

/** Something typed that was not accepted. It stays in its field until it is corrected. */
export interface Refused {
  typed: string;
  told: Told;
  /** The answer that told it. */
  error: Error;
}

/** The texts that were not accepted, each by where it was typed. They outlive the field,
 * which is gone while another list or entry shows. */
export function useRefused() {
  const [refused, setRefused] = useState<Partial<Record<string, Refused>>>({});
  return {
    at: (place: string): Refused | undefined => refused[place],
    keep: (place: string, one: Refused) =>
      setRefused((latest) => ({ ...latest, [place]: one })),
    forget: (place: string) =>
      setRefused((latest) => ({ ...latest, [place]: undefined })),
  };
}
