import { requestThumbnail, type LoadedPicture } from "./thumbnailRequest";
import { sizedAddress, type ThumbnailSize } from "./thumbnailSize";

/** One size of an artwork's thumbnail. */
interface SizedThumbnail {
  /** Names the content and the size, so duplicates share one. */
  key: string;
  address: string;
}

export interface ThumbnailEntry extends SizedThumbnail, LoadedPicture {}

interface ThumbnailSource {
  sha256: string;
  thumbnail_url: string;
}

/** One reason to keep a thumbnail. A place can have two for the same one. */
interface Need {
  /** What shows it, or will. */
  place: HTMLElement;
}

interface HeldThumbnail {
  entry: Promise<ThumbnailEntry>;
  needs: Set<Need>;
  /** Waits for all artwork on the wall, and leaves it most of the connections. */
  afterWall: boolean;
  /** Only for a small cover so far, and not for a place on the wall. */
  coverOnly: boolean;
}

interface Queued {
  thumbnail: SizedThumbnail;
  resolve: (entry: Promise<ThumbnailEntry>) => void;
}

export interface Hold {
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
// Further away than any place near the screen.
const BEHIND_THE_WALL = 1_000_000;

const keyOf = (sha256: string, size: ThumbnailSize) => `${size} ${sha256}`;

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

  /** The thumbnail of an artwork that is in memory: the wanted size, or else the
   * other one, which can be shown until the wanted one arrives. */
  peek(sha256: string, size: ThumbnailSize): ThumbnailEntry | undefined {
    const other = size === "small" ? "large" : "small";
    return (
      this.entries.get(keyOf(sha256, size)) ??
      this.entries.get(keyOf(sha256, other))
    );
  }

  /** Whether an entry is still in memory. Its address no longer works if not. */
  has(entry: ThumbnailEntry): boolean {
    return this.entries.get(entry.key) === entry;
  }

  /**
   * Keep a thumbnail for a place until it is released. Releasing one that has not
   * started loading drops it from the queue, and its entry then never arrives.
   */
  hold(
    source: ThumbnailSource,
    size: ThumbnailSize,
    place: HTMLElement,
    afterWall = false,
  ): Hold {
    return this.holdFor(this.choose(source, size), place, afterWall, false);
  }

  /** Keep what a place shows, for as long as it waits for another size. Returns the
   * way to let go of it. */
  keep(entry: ThumbnailEntry, place: HTMLElement): (() => void) | undefined {
    return this.has(entry)
      ? this.holdFor(entry, place, false, false).release
      : undefined;
  }

  /**
   * Keep a thumbnail only until a small cover is drawn from it. Covers load after
   * all artwork on the wall and take no lasting room from it.
   */
  holdForCover(source: ThumbnailSource, place: HTMLElement): Hold {
    return this.holdFor(this.choose(source, "small"), place, true, true);
  }

  /** Take the large one where a small one is asked for, when only that is there. */
  private choose(
    { sha256, thumbnail_url }: ThumbnailSource,
    size: ThumbnailSize,
  ): SizedThumbnail {
    const there = size === "small" ? this.peek(sha256, size) : undefined;
    return (
      there ?? {
        key: keyOf(sha256, size),
        address: sizedAddress(thumbnail_url, size),
      }
    );
  }

  private holdFor(
    thumbnail: SizedThumbnail,
    place: HTMLElement,
    afterWall: boolean,
    forCover: boolean,
  ): Hold {
    const { key } = thumbnail;
    const held = this.held.get(key) ?? this.startHolding(thumbnail);
    const need: Need = { place };
    held.needs.add(need);
    held.afterWall &&= afterWall;
    held.coverOnly &&= forCover;
    return {
      entry: held.entry,
      release: () => {
        held.needs.delete(need);
        if (held.needs.size === 0 && this.held.get(key) === held) {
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

  private startHolding(thumbnail: SizedThumbnail): HeldThumbnail {
    const { key } = thumbnail;
    const held: HeldThumbnail = {
      afterWall: true,
      // What is in memory already is there for the wall.
      coverOnly: !this.entries.has(key),
      entry: this.load(thumbnail),
      needs: new Set(),
    };
    this.held.set(key, held);
    held.entry.catch(() => {
      // A duplicate that comes near later may still have its file.
      if (this.held.get(key) === held) {
        this.held.delete(key);
      }
    });
    return held;
  }

  private load(thumbnail: SizedThumbnail): Promise<ThumbnailEntry> {
    const { key } = thumbnail;
    const entry = this.entries.get(key);
    if (entry) {
      return Promise.resolve(entry);
    }
    const loading = this.loading.get(key);
    if (loading) {
      return loading;
    }
    return new Promise((resolve) => {
      this.queue.set(key, { thumbnail, resolve });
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
      const loading = this.create(queued.thumbnail).finally(() => {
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
      for (const { place } of held?.needs ?? []) {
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

  private async create(thumbnail: SizedThumbnail): Promise<ThumbnailEntry> {
    const { key, address } = thumbnail;
    const entry = { key, address, ...(await requestThumbnail(address)) };
    this.entries.set(key, entry);
    this.decodedBytes += entry.decodedBytes;
    this.evict();
    return entry;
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
