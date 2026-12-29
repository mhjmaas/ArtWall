import { messages } from "@/features/adding/language/messages";
import { percentOf, sendingProgress } from "@/features/adding/sending/progress";
import { useMessages } from "@/hooks/useMessages";

interface BlankMatProps {
  /** How much of the picture is sent, while the picture waits for that. */
  sent: number | null;
  /** The shape of the picture is known, so its window can be cut. */
  isOpen: boolean;
  /** The picture hangs in it, and it only fades. */
  isOver: boolean;
}

/** What happens on the mat until the picture hangs in it. Its window is cut while the
 * picture is sent, or else daylight passes over it when the wait is long. */
export default function BlankMat({ sent, isOpen, isOver }: BlankMatProps) {
  const { arriving } = useMessages(messages);
  return (
    <>
      {sent === null && !isOver && (
        <div className="mat-daylight" aria-hidden="true" />
      )}
      {sent !== null && (
        <svg
          className="mat-cut"
          {...sendingProgress(arriving.sending, sent)}
        >
          {["mat-cut-edge", "mat-cut-line"].map((className) => (
            <rect
              key={className}
              className={className}
              width="100%"
              height="100%"
              pathLength={100}
              strokeDashoffset={100 - percentOf(sent)}
            />
          ))}
        </svg>
      )}
      {isOpen && (
        <div
          className="mat-window"
          data-over={isOver || undefined}
          aria-hidden="true"
        />
      )}
    </>
  );
}
