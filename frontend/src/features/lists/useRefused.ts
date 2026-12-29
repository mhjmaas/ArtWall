import { useState } from "react";
import type { Language } from "@/lib/language/language";
import type { Told } from "@/lib/told";
import type { ListEntry, ListName } from "./api";

/** What of an entry is typed. */
export type TypedField = "name" | "description";

/** What is typed, and the language that the page had names in then. */
export interface TypedText {
  text: string;
  language: Language;
}

/** Where a change was typed. */
export interface Typed extends TypedText {
  /** Tells the fields of all lists and entries apart. */
  place: string;
  /** What the server calls the field. */
  field: string;
}

export const placeToAdd = (list: ListName) => `${list} add`;
export const placeOf = (
  list: ListName,
  { id }: ListEntry,
  field: TypedField,
) => `${list} ${field} ${id}`;

/** Something typed that was not accepted. It stays in its field until it is corrected. */
export interface Refused {
  typed: string;
  language: Language;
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

export type RefusedTexts = ReturnType<typeof useRefused>;
