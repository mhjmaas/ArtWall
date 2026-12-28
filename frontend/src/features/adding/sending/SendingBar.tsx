import { messages } from "@/features/adding/language/messages";
import { useMessages } from "@/hooks/useMessages";
import { percentOf, sendingProgress } from "./progress";

/** How much of the picture is sent, as a line that fills with ink. */
export default function SendingBar({
  sent,
  className = "",
}: {
  sent: number;
  className?: string;
}) {
  const { arriving } = useMessages(messages);
  return (
    <div
      className={`adding-bar ${className}`}
      {...sendingProgress(arriving.sending, sent)}
    >
      <div style={{ width: `${percentOf(sent)}%` }} />
    </div>
  );
}
