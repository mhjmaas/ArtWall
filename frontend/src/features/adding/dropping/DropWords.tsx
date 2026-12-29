import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/adding/language/messages";

/** The words over the wall while a file is over it. */
export default function DropWords({ over }: { over: boolean }) {
  const { dropping } = useMessages(messages);
  // Always there, so that a screen reader hears the words that come into it.
  return (
    <div role="status">
      {over && (
        <div className="drop-words appears">
          <h2 className="wall-lettering">{dropping.title}</h2>
          <p>{dropping.text}</p>
        </div>
      )}
    </div>
  );
}
