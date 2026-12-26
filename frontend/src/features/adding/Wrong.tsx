import { useState } from "react";

interface WrongProps {
  id: string;
  /** The user pressed something, so the focus moves to what this is about and has it
   * read out. Otherwise it reads itself out. */
  afterPress: boolean;
  children: string;
}

/** What is wrong, read out once. */
export default function Wrong({ id, afterPress, children }: WrongProps) {
  // The focus came or did not come when this appeared.
  const [alerts] = useState(!afterPress);
  return (
    <p
      id={id}
      className="adding-say"
      data-wrong
      role={alerts ? "alert" : undefined}
    >
      {children}
    </p>
  );
}
