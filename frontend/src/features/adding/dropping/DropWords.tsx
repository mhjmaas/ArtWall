/** The words over the wall while a file is over it. */
export default function DropWords({ over }: { over: boolean }) {
  // Always there, so that a screen reader hears the words that come into it.
  return (
    <div role="status">
      {over && (
        <div className="drop-words appears">
          <h2 className="wall-lettering">Drop it to add it to your wall</h2>
          <p>One picture at a time: JPEG, PNG, WebP, TIFF, GIF, or BMP.</p>
        </div>
      )}
    </div>
  );
}
