import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";

interface ScanProgressProps {
  /** The pictures found so far. */
  found: number;
  onFrame: () => void;
}

/** The first scan as it goes on, which the folders wait for. */
export default function ScanProgress({ found, onFrame }: ScanProgressProps) {
  const { scan } = useMessages(messages);
  return (
    <section
      className="first-setup-panel"
      aria-labelledby="scan-progress-heading"
    >
      <h2 id="scan-progress-heading">{scan.title}</h2>
      <p className="first-setup-hint" role="status">
        {scan.text}
      </p>
      <p className="scan-count">
        {scan.found(found, (words) => (
          <span>{words}</span>
        ))}
      </p>
      <div className="first-setup-actions">
        <button type="button" className="button" onClick={onFrame}>
          {scan.toFrame}
        </button>
      </div>
    </section>
  );
}
