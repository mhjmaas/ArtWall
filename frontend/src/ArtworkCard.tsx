import { useEffect, useRef, useState } from "react";
import type { Artwork } from "./api";
import FavoriteButton from "./FavoriteButton";
import { detailPath, isPlainLeftClick } from "./routing";
import { thumbnailCache } from "./thumbnailCache";

type ImageStatus = "loading" | "loaded" | "error";

export default function ArtworkCard({
  artwork,
  onOpen,
  onFavoriteChange,
}: {
  artwork: Artwork;
  onOpen: (artworkId: string) => void;
  onFavoriteChange: (artwork: Artwork) => void;
}) {
  const frameRef = useRef<HTMLDivElement>(null);
  const [cachedThumbnail] = useState(() =>
    thumbnailCache.peek(artwork.sha256),
  );
  const [thumbnailUrl, setThumbnailUrl] = useState<string | null>(
    cachedThumbnail?.url ?? null,
  );
  const [imageStatus, setImageStatus] = useState<ImageStatus>(
    cachedThumbnail ? "loaded" : "loading",
  );
  const [visible, setVisible] = useState(false);
  const cacheKey = artwork.sha256;
  const sourceUrl = artwork.thumbnail_url;

  useEffect(() => {
    const frame = frameRef.current;
    if (!frame) {
      return;
    }
    if (!("IntersectionObserver" in window)) {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { rootMargin: "200px" },
    );
    observer.observe(frame);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!visible && !cachedThumbnail) {
      return;
    }
    let active = true;
    const controller = new AbortController();
    thumbnailCache
      .load({ sha256: cacheKey, thumbnail_url: sourceUrl }, controller.signal)
      .then((entry) => {
        if (!active) {
          return;
        }
        if (thumbnailCache.peek(cacheKey) !== entry) {
          setThumbnailUrl(sourceUrl);
          setImageStatus("loading");
          return;
        }
        setThumbnailUrl(entry.url);
        setImageStatus("loaded");
      })
      .catch(() => {
        if (active) {
          setImageStatus("error");
        }
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [cacheKey, cachedThumbnail, sourceUrl, visible]);

  let placeholderText = "";
  if (imageStatus === "loading") {
    placeholderText = "Preview loading";
  } else if (imageStatus === "error") {
    placeholderText = "Preview unavailable";
  }

  return (
    <article
      className={`art-card relative min-w-0 overflow-hidden border border-line bg-surface shadow-[0_14px_28px_rgba(0,0,0,0.16)] ${imageStatus === "error" ? "has-error" : ""}`}
      data-artwork-id={artwork.id}
    >
      <a
        href={detailPath(artwork.id)}
        className="block no-underline focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-accent"
        onClick={(event) => {
          if (isPlainLeftClick(event)) {
            event.preventDefault();
            onOpen(artwork.id);
          }
        }}
      >
        <div
          ref={frameRef}
          className="artwork-frame relative aspect-[4/3] overflow-hidden bg-frame"
        >
          <div
            className={`placeholder absolute inset-0 grid place-items-center p-5 text-center text-[0.9rem] ${imageStatus === "error" ? "text-ink" : "text-muted"}`}
          >
            {placeholderText}
          </div>
          <img
            src={thumbnailUrl ?? undefined}
            data-thumbnail-url={sourceUrl}
            alt={artwork.title}
            loading="lazy"
            decoding="async"
            className={`absolute inset-0 h-full w-full object-contain transition-opacity duration-200 ease-out motion-reduce:transition-none ${imageStatus === "loaded" ? "is-loaded opacity-100" : "opacity-0"}`}
            onLoad={() => setImageStatus("loaded")}
            onError={() => {
              if (thumbnailUrl?.startsWith("blob:")) {
                setThumbnailUrl(sourceUrl);
                setImageStatus("loading");
              } else {
                setImageStatus("error");
              }
            }}
          />
        </div>
        <div className="card-copy p-3 sm:px-[1.0625rem] sm:py-4 sm:pb-[1.125rem]">
          <h2 className="m-0 text-[1.05rem] font-semibold tracking-[-0.015em] [overflow-wrap:anywhere]">
            {artwork.title}
          </h2>
          <p className="mt-2 text-[0.82rem] leading-[1.45] text-muted [overflow-wrap:anywhere]">
            {artwork.relative_path}
          </p>
        </div>
      </a>
      <FavoriteButton
        artwork={artwork}
        onChange={onFavoriteChange}
        className="absolute right-2 top-2 z-10"
      />
    </article>
  );
}
