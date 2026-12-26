/** A share as a whole percentage, which is only 100 when all of it is sent. */
export const percentOf = (share: number) => Math.floor(share * 100);

/** How much of the picture is sent, as a line that fills with ink. */
export default function SendingBar({
  sent,
  className = "",
}: {
  sent: number;
  className?: string;
}) {
  const percent = percentOf(sent);
  return (
    <div
      className={`adding-bar ${className}`}
      role="progressbar"
      aria-label="Sending your picture"
      aria-valuenow={percent}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div style={{ width: `${percent}%` }} />
    </div>
  );
}
