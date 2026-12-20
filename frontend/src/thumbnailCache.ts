export interface ThumbnailEntry {
  url: string;
  image: HTMLImageElement;
  decodedBytes: number;
}

interface ThumbnailSource {
  sha256: string;
  thumbnail_url: string;
}

interface PendingThumbnail {
  promise: Promise<ThumbnailEntry>;
  controller: AbortController;
  consumers: number;
  settled: boolean;
}

const MAX_ENTRIES = 512;
const MAX_DECODED_BYTES = 512 * 1024 * 1024;

function abortError(): Error {
  const error = new Error("Thumbnail request aborted");
  error.name = "AbortError";
  return error;
}

function decodeImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Thumbnail could not be decoded"));
    image.src = url;
  });
}

class ThumbnailCache {
  private entries = new Map<string, ThumbnailEntry>();
  private pending = new Map<string, PendingThumbnail>();
  private decodedBytes = 0;

  peek(key: string): ThumbnailEntry | undefined {
    return this.entries.get(key);
  }

  get(key: string): ThumbnailEntry | undefined {
    const entry = this.entries.get(key);
    if (entry) {
      this.entries.delete(key);
      this.entries.set(key, entry);
    }
    return entry;
  }

  load(source: ThumbnailSource, signal?: AbortSignal): Promise<ThumbnailEntry> {
    if (signal?.aborted) {
      return Promise.reject(abortError());
    }
    const cached = this.get(source.sha256);
    if (cached) {
      return Promise.resolve(cached);
    }
    const existing = this.pending.get(source.sha256);
    if (existing) {
      existing.consumers += 1;
      return this.consume(existing, signal);
    }

    const controller = new AbortController();
    const pending: PendingThumbnail = {
      promise: this.create(source, controller.signal),
      controller,
      consumers: 1,
      settled: false,
    };
    pending.promise = pending.promise.finally(() => {
      pending.settled = true;
      this.pending.delete(source.sha256);
    });
    this.pending.set(source.sha256, pending);
    return this.consume(pending, signal);
  }

  private consume(
    pending: PendingThumbnail,
    signal?: AbortSignal,
  ): Promise<ThumbnailEntry> {
    if (signal?.aborted) {
      this.releaseConsumer(pending);
      return Promise.reject(abortError());
    }
    return new Promise((resolve, reject) => {
      let finished = false;
      let onAbort: () => void;
      const release = () => {
        if (finished) {
          return;
        }
        finished = true;
        signal?.removeEventListener("abort", onAbort);
        this.releaseConsumer(pending);
      };
      onAbort = () => {
        release();
        reject(abortError());
      };
      signal?.addEventListener("abort", onAbort, { once: true });
      pending.promise.then(
        (entry) => {
          release();
          resolve(entry);
        },
        (error: unknown) => {
          release();
          reject(error);
        },
      );
    });
  }

  private releaseConsumer(pending: PendingThumbnail): void {
    pending.consumers = Math.max(0, pending.consumers - 1);
    if (pending.consumers === 0 && !pending.settled) {
      pending.controller.abort();
    }
  }

  private async create(
    source: ThumbnailSource,
    signal: AbortSignal,
  ): Promise<ThumbnailEntry> {
    const thumbnailUrl = new URL(source.thumbnail_url, window.location.origin);
    if (
      thumbnailUrl.origin !== window.location.origin ||
      thumbnailUrl.pathname !== "/api/art/thumbnail"
    ) {
      throw new Error("Invalid thumbnail URL");
    }
    const response = await fetch(`/api/art/thumbnail${thumbnailUrl.search}`, {
      signal,
    });
    if (!response.ok) {
      throw new Error(`Thumbnail request failed (${response.status})`);
    }
    const url = URL.createObjectURL(await response.blob());
    try {
      const image = await decodeImage(url);
      const previous = this.entries.get(source.sha256);
      if (previous) {
        this.remove(source.sha256, previous);
      }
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

  private remove(key: string, entry: ThumbnailEntry): void {
    this.entries.delete(key);
    this.decodedBytes -= entry.decodedBytes;
    URL.revokeObjectURL(entry.url);
  }

  private evict(): void {
    while (
      this.entries.size > MAX_ENTRIES ||
      this.decodedBytes > MAX_DECODED_BYTES
    ) {
      const oldest = this.entries.keys().next();
      if (oldest.done) {
        return;
      }
      const entry = this.entries.get(oldest.value);
      if (entry) {
        this.remove(oldest.value, entry);
      }
    }
  }
}

export const thumbnailCache = new ThumbnailCache();
