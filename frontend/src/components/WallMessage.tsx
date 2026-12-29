import { useEffect } from "react";
import PassingFrames from "./PassingFrames";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import { loadProblemText, scanProblemText } from "@/lib/wallProblems";
import {
  isFiltered,
  isScanning,
  type FilterState,
  type ScanStep,
  type WallState,
} from "@/lib/wallState";

interface WallMessageProps {
  state: WallState;
  filters: FilterState;
  onAddPicture: () => void;
  onRescan: () => void;
  onReload: () => void;
  onClearFilters: () => void;
}

interface Message {
  title: string;
  text?: string;
  /** Under the text, and changing while one looks at it. */
  detail?: string;
  action?: { label: string; run: () => void };
  /** Beside the action, which is then the main button. */
  link?: { label: string; run: () => void };
  role?: "alert" | "status";
  /** Appears only when the wait is long enough to notice. */
  delayed?: boolean;
  /** Frames pass behind the words, because the wait is long. */
  passing?: boolean;
}

/** Choose the words for a wall without artwork. */
function emptyWallMessage(
  {
    state,
    filters,
    onAddPicture,
    onRescan,
    onReload,
    onClearFilters,
  }: WallMessageProps,
  words: SharedMessages,
): Message {
  const { wall, tryAgain } = words;
  const loading: Message = { title: wall.loading, delayed: true };
  if (state.disconnected) {
    return {
      title: wall.unreachable.title,
      text: wall.unreachable.advice,
      action: { label: tryAgain, run: onReload },
      role: "alert",
      delayed: true,
    };
  }
  if (state.loadProblem) {
    return {
      title: wall.notLoaded.title,
      text: loadProblemText(state.loadProblem, words),
      action: { label: tryAgain, run: onReload },
      role: "alert",
    };
  }
  if (isFiltered(filters)) {
    return state.loading
      ? loading
      : {
          title: wall.noMatch.title,
          text: wall.noMatch.advice,
          action: { label: wall.noMatch.clear, run: onClearFilters },
        };
  }
  if (isScanning(state)) {
    return {
      title: wall.firstScan.title,
      text: wall.firstScan.text,
      detail: state.scanned > 0 ? wall.scan.soFar(state.scanned) : undefined,
      passing: true,
    };
  }
  if (state.changing) {
    return { title: wall.arriving.title, text: wall.arriving.text };
  }
  if (state.scanProblem) {
    return {
      title: wall.scan.notScanned,
      text: scanProblemText(state.scanProblem, words),
      action: { label: wall.rescan, run: onRescan },
      role: "alert",
    };
  }
  return state.loading
    ? loading
    : {
        title: wall.empty.title,
        text: wall.empty.advice,
        action: { label: wall.addPicture, run: onAddPicture },
        link: { label: wall.rescan, run: onRescan },
      };
}

interface WallWordsProps extends Omit<Message, "passing"> {
  heading?: "h1" | "h2";
}

/** Words painted on the wall. */
export function WallWords({
  heading: Heading = "h2",
  role,
  title,
  text,
  detail,
  action,
  link,
  delayed,
}: WallWordsProps) {
  return (
    <div
      className={`wall-message ${delayed ? "appears-delayed" : "appears-after-art"}`}
      role={role}
    >
      <Heading className="wall-lettering text-[clamp(2.5rem,3.6vw,3.25rem)] leading-[1.04]">
        {title}
      </Heading>
      {text && (
        <p className="m-0 text-[1.1875rem] font-semibold text-(--surface-soft)">
          {text}
        </p>
      )}
      {detail && <p className="m-0 tabular-nums">{detail}</p>}
      {action && (
        <div className="flex flex-wrap items-center gap-x-[22px] gap-y-2">
          <button
            type="button"
            className={`button ${link ? "button-filled" : ""}`}
            onClick={action.run}
          >
            {action.label}
          </button>
          {link && (
            <button type="button" className="text-link" onClick={link.run}>
              {link.label}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

/** Words for a wall where no artwork hangs. */
export function EmptyWallMessage(props: WallMessageProps) {
  const { passing, ...message } = emptyWallMessage(
    props,
    useMessages(sharedMessages),
  );
  return (
    <>
      {passing && <PassingFrames />}
      <WallWords key={message.title} {...message} />
    </>
  );
}

/** A small label about an error, with a way to try again. */
export function ErrorNotice({
  className,
  error,
  retry,
}: {
  className: string;
  error: string;
  retry: { label: string; run: () => void };
}) {
  return (
    <div className={`${className} label-card appears`} role="alert">
      <p className="m-0">{error}</p>
      <button type="button" className="text-link" onClick={retry.run}>
        {retry.label}
      </button>
    </div>
  );
}

const PASSING_MS = 12_000;

/** A small label about something that happened, which goes away by itself. */
export function PassingNotice({
  text,
  onPassed,
}: {
  text: string;
  onPassed: () => void;
}) {
  useEffect(() => {
    const timer = window.setTimeout(onPassed, PASSING_MS);
    return () => window.clearTimeout(timer);
  }, [text, onPassed]);
  // An alert, because the user may not expect it.
  return (
    <p className="wall-notice label-card appears" role="alert">
      {text}
    </p>
  );
}

/** A small label by the ledge for scans and errors while artwork hangs. */
export function WallNotice({
  state,
  onRescan,
  onReload,
}: Pick<WallMessageProps, "state" | "onRescan" | "onReload">) {
  const words = useMessages(sharedMessages);
  const { wall, tryAgain } = words;
  const reload = { label: tryAgain, run: onReload };
  let error = state.loadProblem && loadProblemText(state.loadProblem, words);
  if (state.disconnected) {
    error = wall.unreachable.sentence;
  }

  if (!state.disconnected && isScanning(state)) {
    return <ScanNotice step={state.scanStep} />;
  }
  if (error) {
    return <ErrorNotice className="wall-notice" error={error} retry={reload} />;
  }
  if (state.changing) {
    return <ScanNotice step={state.scanStep} />;
  }
  return state.scanProblem ? (
    <ErrorNotice
      className="wall-notice"
      error={scanProblemText(state.scanProblem, words)}
      retry={{ label: wall.rescan, run: onRescan }}
    />
  ) : null;
}

/** What a scan does or did last. */
export function ScanWords({ step }: { step: ScanStep }) {
  const { steps, completed } = useMessages(sharedMessages).wall.scan;
  return step.step === "completed" ? completed(step.count) : steps[step.step];
}

function ScanNotice({ step }: { step: ScanStep }) {
  return (
    <p className="wall-notice label-card appears">
      <ScanWords step={step} />
    </p>
  );
}
