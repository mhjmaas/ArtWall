import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import ConnectionBox from "@/components/ConnectionBox";
import EditField from "@/components/EditField";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, whyRefused } from "@/lib/requestErrors";
import { renameFrame, type Frame } from "@/lib/framesApi";
import FrameTrial from "./FrameTrial";
import { linkWords } from "./linkWords";
import { messages } from "./messages";
import { useFrameLink, type LinkStep } from "./useFrameLink";

interface FrameSettingsProps {
  /** Null for a TV that is still to be connected. */
  frame: Frame | null;
  frames: Frames;
  /** It was connected just now, so its name is what comes next. */
  fresh?: boolean;
  onConnected: (id: string) => void;
  /** Draws the TV beside the fields, as it is at this step. */
  picture?: (step: LinkStep) => ReactNode;
  /** The TV at this address asks the user, or null once it does not any more. */
  onAsking?: (address: string | null) => void;
  /** More settings, below the connection. */
  children?: ReactNode;
}

/** The address and the name of a Frame, whether it is connected, and checking that. */
export default function FrameSettings({
  frame,
  frames,
  fresh = false,
  onConnected,
  picture,
  onAsking,
  children,
}: FrameSettingsProps) {
  const shared = useMessages(sharedMessages);
  const say = useMessages(messages);
  const link = useFrameLink({ frame, frames, onConnected, onAsking });
  const { step } = link;
  const { action, wrong, help, ...words } = linkWords(step, frame, say, shared);
  const wordsId = useId();
  const atRest = step.at === "rest" || step.at === "moved";

  const fields = (
    <div className="frame-fields">
      <div>
        <EditField label={say.address.label} origin={null} problem={undefined}>
          {(control) => (
            <input
              {...control}
              className="edit-input"
              aria-invalid={Boolean(wrong)}
              aria-describedby={wordsId}
              inputMode="decimal"
              autoComplete="off"
              autoCapitalize="off"
              spellCheck={false}
              enterKeyHint="done"
              placeholder="192.168.1.50"
              disabled={step.at === "asking"}
              value={link.address}
              onChange={(event) => link.enter(event.target.value)}
              onBlur={link.leave}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.nativeEvent.isComposing) {
                  link.leave();
                }
              }}
            />
          )}
        </EditField>
        {help && <p className="frame-under">{say.address.help}</p>}
      </div>
      {frame && <NameField frame={frame} frames={frames} fresh={fresh} />}
    </div>
  );

  const box = (
    <ConnectionBox
      {...words}
      wordsId={wordsId}
      action={
        action && {
          label: action.label,
          next: action.does === "connect",
          onPress: {
            connect: link.connect,
            stop: link.stop,
            "try-again": link.tryAgain,
          }[action.does],
        }
      }
    />
  );
  return (
    <div className="frame-settings">
      {picture ? (
        <div className="frame-beside">
          {picture(step)}
          {fields}
        </div>
      ) : (
        fields
      )}
      {box}
      {children}
      {frame?.state === "connected" && atRest && (
        <FrameTrial frame={frame} frames={frames} />
      )}
    </div>
  );
}

/** What the user calls a Frame, saved when the field is left. */
function NameField({
  frame,
  frames,
  fresh,
}: {
  frame: Frame;
  frames: Frames;
  fresh: boolean;
}) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages).name;
  // Null while nothing is typed, so that a name from another device shows.
  const [typed, setTyped] = useState<string | null>(null);
  const name = typed ?? frame.name;
  const [problem, setProblem] = useState<Error | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (fresh) {
      inputRef.current?.focus({ preventScroll: true });
      inputRef.current?.select();
    }
  }, []);

  const save = () => {
    if (typed === null || typed.trim() === frame.name) {
      setTyped(null);
      setProblem(null);
      return;
    }
    renameFrame(frame.id, typed).then(
      (told) => {
        frames.keep(told);
        setTyped((latest) => (latest === typed ? null : latest));
        setProblem(null);
      },
      (reason: unknown) => setProblem(asError(reason)),
    );
  };
  const shown = name.trim();
  return (
    <div>
      <EditField
        label={words.label}
        origin={null}
        problem={problem ? whyRefused(problem, shared) : undefined}
      >
        {(control) => (
          <input
            {...control}
            ref={inputRef}
            className="edit-input"
            autoComplete="off"
            enterKeyHint="done"
            value={name}
            onChange={(event) => setTyped(event.target.value)}
            onBlur={save}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.nativeEvent.isComposing) {
                save();
              }
            }}
          />
        )}
      </EditField>
      {shown && !problem && frames.frames.length < 2 && (
        <p className="frame-under">{words.said(shown)}</p>
      )}
    </div>
  );
}
