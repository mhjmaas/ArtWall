import { useEffect, useRef, useState } from "react";
import { requestRandomChoice, type RandomChoice } from "@/lib/api";
import { asError } from "@/lib/requestErrors";
import type { View } from "@/lib/navigation/navigationView";
import { forDetail, usePreload } from "./usePreload";
import { randomUrl } from "@/lib/navigation/wallRequest";
import { isFiltered, type FilterState, type WallState } from "@/lib/wallState";

const TIMEOUT_MS = 15_000;

export type RandomProblem = Error | "none-left";

export interface RandomWork {
  open: () => void;
  /** Why there is nothing to choose from, or null when there is. */
  reason: "no-match" | "no-art" | null;
  /** Why the last one could not be chosen: an error, or that nothing is left. */
  problem: RandomProblem | null;
  /** The button on the detail page takes the focus when it comes. */
  takesFocus: boolean;
}

interface RandomWorkOptions {
  filters: FilterState;
  /** With what the wall is grouped by, which tells the place of the artwork. */
  state: WallState;
  view: View;
  onOpen: (choice: RandomChoice) => void;
  /** The next one is known, before the user asks for it. */
  onChosen: (position: number) => void;
  /** Nothing matches any more, so the wall shows something that is gone. */
  onNothingLeft: () => void;
}

/**
 * Open a random artwork of the Active result set. The next one is chosen ahead of
 * time, so that its thumbnail is there at once. One that is not ready when the user
 * asks for it opens as soon as it arrives, unless the user goes elsewhere first.
 */
export function useRandomWork({
  filters,
  state,
  view: { detail, trip, randomFocused, finding },
  onOpen,
  onChosen,
  onNothingLeft,
}: RandomWorkOptions): RandomWork {
  const { total, snapshot, loading } = state;
  // The artwork that was open last is not chosen again right after it.
  const leftOutRef = useRef<string | null>(null);
  // On the way to one from the detail page, the next one is chosen as if it were open.
  const openId = trip?.fromDetail ? trip.choice.artwork.id : detail?.artworkId;
  leftOutRef.current = openId ?? leftOutRef.current;
  const url = randomUrl(
    { filters, group: state.group },
    leftOutRef.current,
  );
  const place = `${detail || trip?.fromDetail ? "detail" : "wall"} ${url}`;
  const version = `${snapshot} ${total} ${place}`;

  const [next, setNext] = useState<{ version: string; choice: RandomChoice }>();
  const [failure, setFailure] = useState<{
    place: string;
    problem: RandomProblem;
  }>();
  const requestRef = useRef<AbortController | null>(null);
  const wantedRef = useRef(false);
  const handlersRef = useRef({ onOpen, onChosen, onNothingLeft });
  handlersRef.current = { onOpen, onChosen, onNothingLeft };
  usePreload(forDetail(trip?.choice.artwork ?? next?.choice.artwork), !trip);

  const request = async () => {
    const controller = new AbortController();
    const { signal } = controller;
    requestRef.current = controller;
    const finish = (choice: RandomChoice | null, problem: RandomProblem) => {
      requestRef.current = null;
      const wanted = wantedRef.current;
      wantedRef.current = false;
      if (choice) {
        setNext({ version, choice });
        setFailure(undefined);
        handlersRef.current.onChosen(choice.position);
        if (wanted) {
          handlersRef.current.onOpen(choice);
        }
      } else if (wanted) {
        setFailure({ place, problem });
      }
      return wanted;
    };
    try {
      const choice = await requestRandomChoice(url, {
        signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]),
      });
      if (signal.aborted) {
        return;
      }
      const wanted = finish(choice, "none-left");
      if (wanted && !choice) {
        handlersRef.current.onNothingLeft();
      }
    } catch (error: unknown) {
      if (!signal.aborted) {
        finish(null, asError(error));
      }
    }
  };

  // What was asked for in one place is not for another one.
  useEffect(
    () => () => {
      wantedRef.current = false;
    },
    [place, finding],
  );
  useEffect(() => {
    if (wantedRef.current || (!loading && total > 0)) {
      void request();
    }
    return () => {
      requestRef.current?.abort();
      requestRef.current = null;
    };
  }, [version, loading]);

  const open = () => {
    if (next?.version === version) {
      onOpen(next.choice);
      return;
    }
    wantedRef.current = true;
    if (!requestRef.current) {
      void request();
    }
  };

  const nothing =
    total === 0 && !loading && !state.loadProblem && !state.disconnected;
  return {
    open,
    reason: !nothing
      ? null
      : isFiltered(filters)
        ? "no-match"
        : "no-art",
    problem: failure?.place === place ? failure.problem : null,
    takesFocus: randomFocused,
  };
}
