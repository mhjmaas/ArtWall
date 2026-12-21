import { useRef } from "react";

/** After this long, in milliseconds, a letter starts another word. */
const PAUSE = 700;

/** Find a name by typing how it starts, as in a list of the browser's own. */
export function useTyping(names: string[]) {
  const typedRef = useRef({ text: "", at: 0 });

  /** The place of the name to go to after this letter, or -1 without one. */
  const find = (letter: string, from: number, now: number): number => {
    const last = typedRef.current;
    const text = (now - last.at < PAUSE ? last.text : "") + letter.toLowerCase();
    typedRef.current = { text, at: now };
    // The same letter again goes to the next name that starts with it.
    const again = [...text].every((one) => one === text[0]);
    const start = again ? text[0] : text;
    const first = Math.max(from + (again ? 1 : 0), 0);
    const inTurn = [...names.keys()].map((index) => (first + index) % names.length);
    return (
      inTurn.find((index) => names[index].toLowerCase().startsWith(start)) ?? -1
    );
  };
  /** Let the next letter start another word. */
  const forget = () => {
    typedRef.current = { text: "", at: 0 };
  };
  return { find, forget };
}
