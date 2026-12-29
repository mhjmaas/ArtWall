import FrameScreen from "@/components/FrameScreen";
import { StarIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import type { Frame } from "@/lib/framesApi";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "./messages";

interface FrameTilesProps {
  frames: Frame[];
  /** The one whose settings are open. Null for a new one. */
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  /** A new Frame is being added. */
  adding: boolean;
  /** Its TV asks the user now. */
  asking: boolean;
  onAdd: () => void;
}

/** Each Frame as a small picture of what it shows, and a place to add one. */
export default function FrameTiles({
  frames,
  selectedId,
  onSelect,
  adding,
  asking,
  onAdd,
}: FrameTilesProps) {
  const { frame: frameWords } = useMessages(sharedMessages);
  const { tiles } = useMessages(messages);
  return (
    <ul className="frame-tiles" aria-label={tiles.label}>
      {frames.map((frame) => (
        <li key={frame.id}>
          <button
            type="button"
            className="frame-tile"
            aria-pressed={frame.id === selectedId}
            onClick={() => onSelect(frame.id)}
          >
            <FrameScreen
              artwork={frame.shows}
              dot
              label={
                frame.shows ? frameWords.shows(frame.shows.title) : undefined
              }
            />
            <b>
              <span>{frame.name}</span>
              {frame.favorite && frames.length > 1 && (
                <StarIcon label={frameWords.favorite} />
              )}
            </b>
            <small>{frameWords.state[frame.state]}</small>
          </button>
        </li>
      ))}
      <li>
        {adding ? (
          <button
            type="button"
            className="frame-tile"
            aria-pressed={selectedId === null}
            onClick={() => onSelect(null)}
          >
            <FrameScreen artwork={null}>
              {asking && (
                <span className="frame-tile-asks">{tiles.question}</span>
              )}
            </FrameScreen>
            <b>
              <span>{tiles.new}</span>
            </b>
            <small>{tiles.notConnected}</small>
          </button>
        ) : (
          <button type="button" className="frame-tile" onClick={onAdd}>
            <span className="frame-add">
              <svg
                viewBox="0 0 22 22"
                className="size-5.5"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                aria-hidden="true"
              >
                <path d="M11 3v16M3 11h16" />
              </svg>
            </span>
            <b>
              <span>{tiles.add}</span>
            </b>
          </button>
        )}
      </li>
    </ul>
  );
}
