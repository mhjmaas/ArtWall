import { useId, type CSSProperties, type Ref } from "react";
import SendButton from "./SendButton";
import type { Sender } from "./sendApi";
import type { Sending } from "./useSending";

// The mat looks wider on a swatch than it is, so that the small pictures differ.
const SWATCH_MAT_SCALE = 1.6;

interface SwatchStyle extends CSSProperties {
  "--swatch-color"?: string;
  "--swatch-mat"?: string;
}

interface SwatchProps {
  /** The radio group it is in. */
  group: string;
  label: string;
  checked: boolean;
  onChoose: () => void;
  className?: string;
  style?: SwatchStyle;
}

function Swatch({
  group,
  label,
  checked,
  onChoose,
  className = "",
  style,
}: SwatchProps) {
  return (
    <label className="swatch">
      <input
        type="radio"
        name={group}
        checked={checked}
        onChange={onChoose}
      />
      <span className={`swatch-sample ${className}`} style={style} />
      {label}
    </label>
  );
}

function MatChoices({ sender, sending }: { sender: Sender; sending: Sending }) {
  const { matType, matColor, pending, chooseType, chooseColor } = sending;
  const id = useId();
  return (
    <>
      <fieldset className="swatches" disabled={pending}>
        <legend>Mat</legend>
        <Swatch
          group={`${id}-mat`}
          label="None"
          checked={!matType}
          onChoose={() => chooseType(null)}
          className="swatch-picture"
        />
        {sender.mat_types.map(({ id: typeId, name, width_percent: width }) => (
          <Swatch
            key={typeId}
            group={`${id}-mat`}
            label={name}
            checked={matType?.id === typeId}
            onChoose={() => chooseType(typeId)}
            className="swatch-picture"
            style={{
              "--swatch-color": matColor?.value,
              "--swatch-mat": `${width * SWATCH_MAT_SCALE}%`,
            }}
          />
        ))}
      </fieldset>
      {sender.mat_types.length > 0 && (
        <fieldset className="swatches" disabled={pending}>
          <legend>Color</legend>
          {sender.mat_colors.map(({ id: colorId, name, value }) => (
            <Swatch
              key={colorId}
              group={`${id}-color`}
              label={name}
              checked={matType !== undefined && matColor?.id === colorId}
              onChoose={() => chooseColor(colorId)}
              style={{ "--swatch-color": value }}
            />
          ))}
        </fieldset>
      )}
    </>
  );
}

function CancelButton({ sending }: { sending: Sending }) {
  return (
    <button type="button" className="button" onClick={sending.cancel}>
      Cancel
    </button>
  );
}

/** Sends the artwork as it is shown. */
function SendNowButton({ sending }: { sending: Sending }) {
  const { sender, pending, sendError, send } = sending;
  return (
    <SendButton busy={pending} unavailable={!sender} onPress={send}>
      {pending ? "Sending…" : sendError ? "Try again" : "Send now"}
    </SendButton>
  );
}

/** The panel's buttons on the ledge, while the panel hangs below the artwork. */
export function SendLedge({ sending }: { sending: Sending }) {
  return (
    <>
      <CancelButton sending={sending} />
      <SendNowButton sending={sending} />
      {sending.sendError && (
        <p role="alert" className="detail-notice label-card">
          {sending.sendError}
        </p>
      )}
    </>
  );
}

interface SendPanelProps {
  sending: Sending;
  ref?: Ref<HTMLElement>;
}

/** Takes the label's place to choose a mat, which the artwork shows at once. */
export default function SendPanel({ sending, ref }: SendPanelProps) {
  const headingId = useId();
  const { sender, error, retry, sendError, cancel } = sending;
  return (
    <section
      ref={ref}
      className="send-panel label-card outline-none"
      aria-labelledby={headingId}
      tabIndex={-1}
      onKeyDown={(event) => {
        // The page leaves the keys alone in a field, and a swatch is one.
        if (event.key === "Escape") {
          event.preventDefault();
          cancel();
        }
      }}
    >
      <div className="send-choices">
        <h1
          id={headingId}
          className="m-0 text-[1.6875rem] font-bold leading-[1.12] tracking-[-0.015em] text-balance"
        >
          {sender?.target ? `Send to the ${sender.target}` : "Send to Frame"}
        </h1>
        <p className="mb-0 mt-1.5 text-(--surface-soft)">
          The picture shows how it will look.
        </p>
        {sender && <MatChoices sender={sender} sending={sending} />}
        {!sender && !error && (
          <p role="status" className="wall-message-delayed mb-0 mt-4.5">
            Loading the mats…
          </p>
        )}
        {error && (
          <div role="alert" className="mt-4">
            <p className="m-0">{error}</p>
            <button
              type="button"
              className="text-link"
              onClick={(event) => {
                // This button goes away, so the focus moves to what it is about.
                event.currentTarget.closest("section")?.focus();
                retry();
              }}
            >
              Try again
            </button>
          </div>
        )}
      </div>
      <div className="send-panel-actions">
        {sendError && (
          <p role="alert" className="m-0 w-full">
            {sendError}
          </p>
        )}
        <SendNowButton sending={sending} />
        <CancelButton sending={sending} />
      </div>
    </section>
  );
}
