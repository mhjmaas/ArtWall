import PassingFrames from "@/components/PassingFrames";

interface ScanProgressProps {
  /** The pictures found so far. */
  found: number;
  onFrame: () => void;
}

/** The first scan as it goes on, which step 1 waits for. */
export default function ScanProgress({ found, onFrame }: ScanProgressProps) {
  return (
    <>
      <PassingFrames />
      <section
        className="first-setup-panel label-card"
        aria-labelledby="scan-progress-heading"
      >
        <h2 id="scan-progress-heading">Artwall is looking through your pictures</h2>
        <p className="first-setup-hint" role="status">
          You can mark the folders once it is done. With 80,000 pictures, that
          takes about 15 minutes.
        </p>
        <p className="scan-count">
          {found.toLocaleString("en")} <span>pictures found</span>
        </p>
        <div className="first-setup-actions">
          <button type="button" className="button" onClick={onFrame}>
            Connect your Frame meanwhile
          </button>
        </div>
      </section>
    </>
  );
}
