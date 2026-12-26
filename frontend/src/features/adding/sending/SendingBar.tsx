import { percentOf, sendingProgress } from "./progress";

/** How much of the picture is sent, as a line that fills with ink. */
export default function SendingBar({
  sent,
  className = "",
}: {
  sent: number;
  className?: string;
}) {
  return (
    <div className={`adding-bar ${className}`} {...sendingProgress(sent)}>
      <div style={{ width: `${percentOf(sent)}%` }} />
    </div>
  );
}
