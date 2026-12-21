import { withPrefix } from "./navigation/prefix";

export interface ThumbnailEntry {
  url: string;
  /** Keeps the decoded picture ready for the next place that shows it. */
  image: HTMLImageElement;
  decodedBytes: number;
}

interface ThumbnailSource {
  sha256: string;
  thumbnail_url: string;
}

interface HeldThumbnail {
  entry: Promise<ThumbnailEntry>;
  /** The places near the screen that show it; duplicates share one thumbnail. */
  places: Set<HTMLElement>;
  /** Waits for all artwork on the wall, and leaves it most of the connections. */
  afterWall: boolean;
  /** Only for a small cover so far, and not for a place on the wall. */
  coverOnly: boolean;
}

interface Queued {
  source: ThumbnailSource;
  resolve: (entry: Promise<ThumbnailEntry>) => void;
}

interface Hold {
  entry: Promise<ThumbnailEntry>;
  release: () => void;
}

const MAX_ENTRIES = 512;
const MAX_DECODED_BYTES = 512 * 1024 * 1024;
// A browser opens six connections to a server. One carries the scan status, and one
// stays free for the wall's artwork or an original.
const MAX_LOADING = 4;
// What loads after the wall leaves the others to artwork that comes near meanwhile.
const MAX_LOADING_AFTER_WALL = 2;
const LOADING_TIMEOUT_MS = 60_000;
// Further away than any place near the screen.
const BEHIND_THE_WALL = 1_000_000;

function decodeImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Thumbnail could not be decoded"));
    image.src = url;
  });
}

/** How far a place is from the screen, in pixels. */
function distanceFromScreen(place: HTMLElement): number {
  const { left, right, top, bottom } = place.getBoundingClientRect();
  return (
    Math.max(0, left - window.innerWidth, -right) +
    Math.max(0, top - window.innerHeight, -bottom)
  );
}

/**
 * Loads thumbnails for the places near the screen, nearest first, and keeps the
 * recent ones. A held thumbnail is never evicted, even if that exceeds the caps:
 * evicting what is on screen would only load it again.
 */
class ThumbnailCache {
  // In order of use, the least recent first.
  private entries = new Map<string, ThumbnailEntry>();
  private held = new Map<string, HeldThumbnail>();
  private queue = new Map<string, Queued>();
  private loading = new Map<string, Promise<ThumbnailEntry>>();
  private loadingAfterWall = 0;
  private decodedBytes = 0;

  peek(key: string): ThumbnailEntry | undefined {
    return this.entries.get(key);
  }

  /**
   * Keep a thumbnail for a place until it is released. Releasing one that has not
   * started loading drops it from the queue, and its entry then never arrives.
   */
  hold(
    source: ThumbnailSource,
    place: HTMLElement,
    afterWall = false,
  ): Hold {
    return this.holdFor(source, place, afterWall, false);
  }

  /**
   * Keep a thumbnail only until a small cover is drawn from it. Covers load after
   * all artwork on the wall and take no lasting room from it.
   */
  holdForCover(source: ThumbnailSource, place: HTMLElement): Hold {
    return this.holdFor(source, place, true, true);
  }

  private holdFor(
    source: ThumbnailSource,
    place: HTMLElement,
    afterWall: boolean,
    forCover: boolean,
  ): Hold {
    const key = source.sha256;
    const held = this.held.get(key) ?? this.startHolding(source);
    held.places.add(place);
    held.afterWall &&= afterWall;
    held.coverOnly &&= forCover;
    return {
      entry: held.entry,
      release: () => {
        held.places.delete(place);
        if (held.places.size === 0 && this.held.get(key) === held) {
          this.held.delete(key);
          this.queue.delete(key);
          if (held.coverOnly) {
            this.discard(key);
          } else {
            this.markUsed(key);
            this.evict();
          }
        }
      },
    };
  }

  private startHolding(source: ThumbnailSource): HeldThumbnail {
    const held: HeldThumbnail = {
      afterWall: true,
      // What is in memory already is there for the wall.
      coverOnly: !this.entries.has(source.sha256),
      entry: this.load(source),
      places: new Set(),
    };
    this.held.set(source.sha256, held);
    held.entry.catch(() => {
      // A duplicate that comes near later may still have its file.
      if (this.held.get(source.sha256) === held) {
        this.held.delete(source.sha256);
      }
    });
    return held;
  }

  private load(source: ThumbnailSource): Promise<ThumbnailEntry> {
    const key = source.sha256;
    const entry = this.entries.get(key);
    if (entry) {
      return Promise.resolve(entry);
    }
    const loading = this.loading.get(key);
    if (loading) {
      return loading;
    }
    return new Promise((resolve) => {
      this.queue.set(key, { source, resolve });
      // Wait for the other places that come near at the same moment.
      queueMicrotask(() => this.loadNearest());
    });
  }

  private loadNearest(): void {
    while (this.loading.size < MAX_LOADING) {
      const key = this.nearestQueued();
      const queued = key === undefined ? undefined : this.queue.get(key);
      if (key === undefined || !queued) {
        return;
      }
      const afterWall = this.held.get(key)?.afterWall ?? false;
      const forCover = this.held.get(key)?.coverOnly ?? false;
      if (afterWall && this.loadingAfterWall === MAX_LOADING_AFTER_WALL) {
        return;
      }
      this.queue.delete(key);
      this.loadingAfterWall += afterWall ? 1 : 0;
      // This always runs to its end. The server renders the thumbnail anyway, and
      // stopping early would let its work pile up behind a fast scroll.
      const loading = this.create(queued.source).finally(() => {
        this.loading.delete(key);
        this.loadingAfterWall -= afterWall ? 1 : 0;
        if (forCover && !this.held.has(key)) {
          // The cover left the screen while this was loading.
          this.discard(key);
        }
        this.loadNearest();
      });
      this.loading.set(key, loading);
      queued.resolve(loading);
    }
  }

  /** Choose what to load next, with the artwork on the wall before the rest. */
  private nearestQueued(): string | undefined {
    let nearest: string | undefined;
    let shortest = Infinity;
    for (const key of this.queue.keys()) {
      const held = this.held.get(key);
      for (const place of held?.places ?? []) {
        const distance =
          distanceFromScreen(place) + (held?.afterWall ? BEHIND_THE_WALL : 0);
        if (distance < shortest) {
          nearest = key;
          shortest = distance;
        }
      }
    }
    return nearest;
  }

  private async create(source: ThumbnailSource): Promise<ThumbnailEntry> {
    const thumbnailUrl = new URL(source.thumbnail_url, window.location.origin);
    if (
      thumbnailUrl.origin !== window.location.origin ||
      thumbnailUrl.pathname !== "/api/art/thumbnail"
    ) {
      throw new Error("Invalid thumbnail URL");
    }
    const response = await fetch(withPrefix(`/api/art/thumbnail${thumbnailUrl.search}`), {
      signal: AbortSignal.timeout(LOADING_TIMEOUT_MS),
    });
    if (!response.ok) {
      throw new Error(`Thumbnail request failed (${response.status})`);
    }
    const url = URL.createObjectURL(await response.blob());
    try {
      const image = await decodeImage(url);
      const entry = {
        url,
        image,
        decodedBytes: Math.max(1, image.naturalWidth * image.naturalHeight * 4),
      };
      this.entries.set(source.sha256, entry);
      this.decodedBytes += entry.decodedBytes;
      this.evict();
      return entry;
    } catch (error) {
      URL.revokeObjectURL(url);
      throw error;
    }
  }

  private markUsed(key: string): void {
    const entry = this.entries.get(key);
    if (entry) {
      this.entries.delete(key);
      this.entries.set(key, entry);
    }
  }

  private evict(): void {
    for (const key of this.entries.keys()) {
      if (
        this.entries.size <= MAX_ENTRIES &&
        this.decodedBytes <= MAX_DECODED_BYTES
      ) {
        return;
      }
      if (!this.held.has(key)) {
        this.discard(key);
      }
    }
  }

  private discard(key: string): void {
    const entry = this.entries.get(key);
    if (entry) {
      this.entries.delete(key);
      this.decodedBytes -= entry.decodedBytes;
      URL.revokeObjectURL(entry.url);
    }
  }
}

export const thumbnailCache = new ThumbnailCache();
