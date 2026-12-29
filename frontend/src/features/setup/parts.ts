import type { ReactNode } from "react";

/** Something in a part that is saved by hand, because half of it does not work. */
export interface UnsavedWork {
  /** The number of unsaved changes, which every way out asks about. */
  changes: number;
  /** What to tell instead of that number. */
  note?: string;
  saving: boolean;
  /** Why it could not be saved, when that is about no field. */
  error: string | null;
  /** The form that the main button sends, which has to be in the page. */
  formId: string;
  save: string;
  /** Drops the changes, and stays. Without it, "Cancel" is the way up. */
  onCancel?: () => void;
}

/** Fields that are saved by leaving them, so every way out waits for that. */
export interface LeftFields {
  /** The number of fields with something that is not stored. */
  unsaved: number;
  /** Leave all of them, and tell whether they are stored, whether something came up
   * that the user has to see, or whether only what they saw before is left. */
  settle: () => Promise<"stored" | "stopped" | "standing">;
}

/** What is open a level deeper in a part, in the place of the part itself. */
export interface SetupLevel {
  id: string;
  /** What is a level up, as the way there calls it. */
  up: string;
  title: string;
  /** Stands beside the title. Null keeps the room for what may come there. */
  beside?: ReactNode;
  content: ReactNode;
  /** The user starts by filling something in, so the first field gets the focus. */
  startsInField?: boolean;
  work?: UnsavedWork;
  fields?: LeftFields;
}

/** One part of Settings, which the menu shows by its name and a note. */
export interface SetupPart {
  id: string;
  name: string;
  note: ReactNode;
  /** The heading of the part, and what to know before using it. */
  title: string;
  hint: string;
  /**
   * What the part shows first. What leads a level deeper in it has the ID of that
   * level as its `data-level`, so that the focus finds the way back to it.
   */
  content: ReactNode;
  level?: SetupLevel;
  /** What came of the last change, when that does not show by itself. */
  told?: string | null;
}
