import { useEffect, useRef, useState } from "react";
import { thumbnailOf, type BusyWork, type QueueStatus } from "@/features/curator/queueApi";

/** The works that are done stay for this long at most until the next ones are there, as
 * the wall that hung before does. */
const HOLD_MS = 700;

interface Held {
  told: QueueStatus;
  /** The works to show as busy. */
  busy: BusyWork[];
  holds: boolean;
  /** Works stayed for as long as they may. */
  overdue: boolean;
}

/** Tell whether the places of works that are done are taken, or stay empty. A work that
 * is done leaves a moment before the next one is told. */
function isFilled(told: QueueStatus, places: number): boolean {
  // Those that it is at count in both.
  const waiting = told.counts.waiting + (told.translating?.to_do ?? 0);
  return (
    told.state !== "working" ||
    told.busy.length >= places ||
    waiting <= told.busy.length
  );
}

function follow(
  held: Held | null,
  told: QueueStatus,
  loaded: ReadonlySet<string>,
): Held {
  const settled = { told, busy: told.busy, holds: false, overdue: false };
  if (!held || held.busy.length === 0) {
    return settled;
  }
  const first = told.busy[0];
  const isReady =
    !first || first.id === held.busy[0]?.id || loaded.has(first.id);
  if (held.overdue || (isFilled(told, held.busy.length) && isReady)) {
    return settled;
  }
  const now = new Map(told.busy.map((work) => [work.id, work]));
  return {
    ...held,
    told,
    busy: held.busy.map((work) => now.get(work.id) ?? work),
    holds: true,
  };
}

/** Load the pictures of the work that the Curator is at and of the one that is next,
 * and tell which are there, or cannot be. */
function useLoadedPictures(ids: string[]): ReadonlySet<string> {
  const [loaded, setLoaded] = useState<ReadonlySet<string>>(new Set());
  // Kept, so that the page shows them without loading them again.
  const imagesRef = useRef(new Map<string, HTMLImageElement>());
  const wanted = JSON.stringify(ids);

  useEffect(() => {
    const images = imagesRef.current;
    const wantedIds = new Set(JSON.parse(wanted) as string[]);
    for (const id of images.keys()) {
      if (!wantedIds.has(id)) {
        images.delete(id);
      }
    }
    for (const id of wantedIds) {
      if (images.has(id)) {
        continue;
      }
      const image = new Image();
      images.set(id, image);
      image.src = thumbnailOf(id, "large");
      const done = () => {
        if (images.get(id) === image) {
          setLoaded(
            (before) =>
              new Set([...before, id].filter((one) => images.has(one))),
          );
        }
      };
      // A picture that cannot be loaded keeps nothing waiting.
      image.decode().then(done, done);
    }
  }, [wanted]);

  return loaded;
}

/**
 * The status of the queue for a page that shows the busy works: a work that is done
 * stays until the next one takes its place and its picture is there, so that the page
 * does not make room for a moment and take it back.
 */
export function useSteadyStatus(status: QueueStatus): QueueStatus;
export function useSteadyStatus(status: QueueStatus | null): QueueStatus | null;
export function useSteadyStatus(
  status: QueueStatus | null,
): QueueStatus | null {
  const loaded = useLoadedPictures(
    status?.busy.slice(0, 2).map(({ id }) => id) ?? [],
  );
  const [kept, setKept] = useState<{
    held: Held;
    loaded: ReadonlySet<string>;
  } | null>(null);
  let held = kept?.held ?? null;
  if (status && (held?.told !== status || kept?.loaded !== loaded)) {
    held = follow(held, status, loaded);
    setKept({ held, loaded });
  }

  const holds = held?.holds ?? false;
  useEffect(() => {
    if (!holds) {
      return;
    }
    const timer = window.setTimeout(() => {
      setKept(
        (now) =>
          now && {
            ...now,
            held: follow({ ...now.held, overdue: true }, now.held.told, now.loaded),
          },
      );
    }, HOLD_MS);
    return () => window.clearTimeout(timer);
  }, [holds]);

  if (!status || !held) {
    return null;
  }
  // A work that was curated again lately is there once, as it is now.
  const finished = status.finished.filter(
    ({ id }, index, all) => all.findIndex((work) => work.id === id) === index,
  );
  return { ...status, busy: held.busy, finished };
}
