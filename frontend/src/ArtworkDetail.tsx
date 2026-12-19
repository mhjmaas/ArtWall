import { useEffect, useState } from "react";
import { errorMessage, requestArtwork, type Artwork } from "./api";
import FavoriteButton from "./FavoriteButton";
import { isPlainLeftClick } from "./routing";

const ORIGINAL_TIMEOUT_MS = 30_000;

type ImageStatus = "loading" | "loaded" | "error";

interface ArtworkDetailProps {
  artworkId: string;
  onClose: () => void;
  onFavoriteChange: (artwork: Artwork) => void;
}

function orientationLabel(artwork: Artwork): string {
  if (artwork.width === null || artwork.height === null) {
    return "Unknown";
  }

  const rotates = artwork.orientation !== null &&
    artwork.orientation >= 5 &&
    artwork.orientation <= 8;
  const width = rotates ? artwork.height : artwork.width;
  const height = rotates ? artwork.width : artwork.height;
  if (width === height) {
    return "Square";
  }
  return width > height ? "Landscape" : "Portrait";
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 10 ? 1 : 2)} ${units[unit]}`;
}

function formatModifiedAt(timestamp: number): string {
  return new Date(timestamp * 1000).toLocaleString();
}

function MetadataRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[7.5rem_minmax(0,1fr)] gap-3 border-t border-line py-3">
      <dt className="m-0 text-[0.82rem] leading-[1.45] text-muted">{label}</dt>
      <dd className="m-0 break-words text-[0.95rem] leading-[1.45] text-ink">
        {value}
      </dd>
    </div>
  );
}

export default function ArtworkDetail({
  artworkId,
  onClose,
  onFavoriteChange,
}: ArtworkDetailProps) {
  const [artwork, setArtwork] = useState<Artwork | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [imageStatus, setImageStatus] = useState<ImageStatus>("loading");
  const [imageAttempt, setImageAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    setArtwork(null);
    setLoadError(null);
    setImageStatus("loading");

    requestArtwork(`/api/art/${encodeURIComponent(artworkId)}`)
      .then((payload) => {
        if (active) {
          setArtwork(payload);
        }
      })
      .catch((error: unknown) => {
        if (active) {
          setLoadError(`The artwork details could not be loaded. ${errorMessage(error)}`);
        }
      });

    return () => {
      active = false;
    };
  }, [artworkId]);

  useEffect(() => {
    if (!artwork || imageStatus !== "loading") {
      return;
    }

    const timeout = window.setTimeout(() => {
      setImageStatus("error");
    }, ORIGINAL_TIMEOUT_MS);
    return () => window.clearTimeout(timeout);
  }, [artwork, imageAttempt, imageStatus]);

  const retryOriginal = () => {
    setImageStatus("loading");
    setImageAttempt((attempt) => attempt + 1);
  };

  const favoriteChanged = (updated: Artwork) => {
    setArtwork(updated);
    onFavoriteChange(updated);
  };

  const dimensions =
    artwork && artwork.width !== null && artwork.height !== null
      ? `${artwork.width} × ${artwork.height}`
      : "Unknown";

  return (
    <div className="min-h-screen bg-ground text-ink">
      <header className="mx-auto flex w-full max-w-[90rem] items-center justify-between gap-6 px-3.5 py-7 sm:px-6 sm:py-10">
        <a
          href="/"
          className="text-[0.95rem] font-semibold text-ink underline decoration-line underline-offset-4 transition-colors motion-reduce:transition-none hover:text-accent focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent"
          onClick={(event) => {
            if (isPlainLeftClick(event)) {
              event.preventDefault();
              onClose();
            }
          }}
        >
          Back to wall
        </a>
        <span className="text-[0.95rem] text-muted">Artwall</span>
      </header>

      {loadError && (
        <main className="mx-auto w-full max-w-[90rem] px-3.5 sm:px-6">
          <p role="alert" className="border border-accent p-6 text-ink">
            {loadError}
          </p>
        </main>
      )}
      {!loadError && !artwork && (
        <main className="mx-auto w-full max-w-[90rem] px-3.5 sm:px-6">
          <p role="status" className="text-muted">
            Loading artwork…
          </p>
        </main>
      )}
      {!loadError && artwork && (
        <main
          id="artwork-detail"
          className="mx-auto grid w-full max-w-[90rem] gap-6 px-3.5 pb-12 sm:px-6 lg:grid-cols-[minmax(0,2fr)_minmax(18rem,1fr)]"
        >
          <section aria-label="Original artwork" className="min-w-0">
            <div className="relative h-[55vh] min-h-[18rem] overflow-hidden border border-line bg-frame">
              {imageStatus !== "loaded" && (
                <div className="absolute inset-0 grid place-items-center p-6 text-center text-[0.9rem] text-muted">
                  {imageStatus === "loading"
                    ? "Original loading…"
                    : "Original unavailable"}
                </div>
              )}
              {imageStatus !== "error" && (
                <img
                  key={`${artwork.id}:${imageAttempt}`}
                  src={artwork.original_url}
                  alt={artwork.title}
                  decoding="async"
                  className={`absolute inset-0 h-full w-full object-contain transition-opacity duration-200 ease-out motion-reduce:transition-none ${imageStatus === "loaded" ? "opacity-100" : "opacity-0"}`}
                  onLoad={() => setImageStatus("loaded")}
                  onError={() => setImageStatus("error")}
                />
              )}
            </div>
            {imageStatus === "error" && (
              <div role="alert" className="mt-4 border border-accent p-4">
                <p className="m-0 text-ink">
                  The original could not be loaded. It may be too large, unsupported, or corrupt.
                </p>
                <button
                  type="button"
                  className="mt-4 cursor-pointer border border-line px-4 py-3 font-semibold text-ink transition-colors motion-reduce:transition-none hover:border-accent hover:text-accent focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent"
                  onClick={retryOriginal}
                >
                  Try again
                </button>
              </div>
            )}
          </section>

          <aside className="min-w-0 border border-line bg-surface p-5 sm:p-6" aria-label="Artwork metadata">
            <div className="flex items-start justify-between gap-4">
              <h1 className="m-0 text-[1.05rem] font-semibold leading-tight tracking-[-0.02em] [overflow-wrap:anywhere]">
                {artwork.title}
              </h1>
              <FavoriteButton
                artwork={artwork}
                onChange={favoriteChanged}
                className="flex-none"
              />
            </div>
            <dl className="mt-6">
              <MetadataRow label="Artist" value={artwork.artist ?? "Unknown"} />
              <MetadataRow label="Year" value={artwork.year?.toString() ?? "Unknown"} />
              {artwork.tags && artwork.tags.length > 0 && (
                <MetadataRow label="Tags" value={artwork.tags.join(", ")} />
              )}
              {artwork.collections && artwork.collections.length > 0 && (
                <MetadataRow label="Collections" value={artwork.collections.join(", ")} />
              )}
              <MetadataRow label="Filename" value={artwork.filename} />
              <MetadataRow label="Folder" value={artwork.folder || "Art root"} />
              <MetadataRow label="Format" value={artwork.format ?? "Unknown"} />
              <MetadataRow label="Dimensions" value={dimensions} />
              <MetadataRow label="Orientation" value={orientationLabel(artwork)} />
              <MetadataRow label="File size" value={formatFileSize(artwork.file_size)} />
              <MetadataRow label="Modified" value={formatModifiedAt(artwork.modified_at)} />
            </dl>
          </aside>
        </main>
      )}
    </div>
  );
}
