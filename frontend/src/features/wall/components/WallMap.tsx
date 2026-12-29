import {
  memo,
  useRef,
  useSyncExternalStore,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
} from "react";
import type { MapWays } from "@/features/wall/hooks/useWallWays";
import type { Hang } from "@/features/wall/lib/hang";
import type { WallPosition } from "@/features/wall/lib/wallPosition";
import type { WallSection } from "@/lib/wallSections";
import { messages } from "@/features/wall/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";

// A run of folders too small to see is drawn as segments of about this share.
const MIN_SHARE = 1 / 80;
// A press that moves less than this many pixels is no drag yet.
const DRAG_FROM = 4;

/** A part of the map, as shares of its width. */
interface Segment {
  start: number;
  size: number;
}

/** Divide the map by the sections, merging neighbors that are too small. */
function mapSegments(sections: readonly WallSection[], total: number) {
  const segments: Segment[] = [];
  let start = 0;
  let size = 0;
  const close = () => {
    if (size > 0) {
      segments.push({ start, size });
      start += size;
      size = 0;
    }
  };
  for (const { count } of sections) {
    const share = count / total;
    if (share >= MIN_SHARE || size >= MIN_SHARE) {
      close();
    }
    size += share;
  }
  close();
  return segments;
}

function segmentStyle({ start, size }: Segment): CSSProperties {
  return {
    left: `${start * 100}%`,
    width: `calc(${size * 100}% - 2px)`,
  };
}

const MapSegments = memo(function MapSegments({
  sections,
  total,
}: {
  sections: readonly WallSection[];
  total: number;
}) {
  return mapSegments(sections, total).map((segment) => (
    <i
      key={segment.start}
      className="wall-map-segment"
      style={segmentStyle(segment)}
    />
  ));
});

interface WallMapProps {
  hang: Hang;
  position: WallPosition;
  /** Count within each section, because works hang in several. */
  bySection: boolean;
  ways: MapWays;
}

/** A press on the map, until it is let go. */
interface Press {
  /** Where on the screen it started, and whether it became a drag. */
  x: number;
  isDrag: boolean;
  /** The wall glides to where it was pressed. */
  went: boolean;
}

/** A strip of the whole wall, which shows and changes where the screen is. */
export default function WallMap({
  hang,
  position,
  bySection,
  ways,
}: WallMapProps) {
  const { map } = useMessages(messages);
  const { places } = useMessages(sharedMessages);
  const { sections, count } = hang;
  // A new hang may be shorter than the one before it.
  const current = Math.min(
    useSyncExternalStore(position.subscribe, position.get),
    count - 1,
  );
  const section = hang.sectionOf(current);
  const { name, count: sectionCount } = sections[section];
  const sectionStart = hang.sectionStart(section);
  const here: Segment = {
    start: sectionStart / count,
    size: sectionCount / count,
  };
  const label = bySection
    ? places.position(current - sectionStart + 1, sectionCount)
    : places.position(current + 1, count);

  const pressRef = useRef<Press | null>(null);
  const startPress = ({ clientX }: PointerEvent) => {
    const press: Press = { x: clientX, isDrag: false, went: false };
    pressRef.current = press;
    // The hand can leave the map on a drag.
    const letGo = new AbortController();
    const { signal } = letGo;
    const end = () => {
      letGo.abort();
      pressRef.current = null;
    };
    window.addEventListener(
      "pointermove",
      (event) => {
        press.isDrag ||= Math.abs(event.clientX - press.x) >= DRAG_FROM;
      },
      // Before the map hears of its new value.
      { capture: true, signal },
    );
    window.addEventListener("pointerup", end, { signal });
    window.addEventListener("pointercancel", end, { signal });
  };
  const goTo = (target: number) => {
    const press = pressRef.current;
    if (!press) {
      ways.jump(target);
    } else if (press.isDrag) {
      ways.follow(target);
    } else if (!press.went) {
      press.went = true;
      ways.glide(target);
    }
  };

  const jumpByPage = (event: KeyboardEvent) => {
    const step = { PageDown: 1, PageUp: -1 }[event.key];
    if (!step) {
      return;
    }
    // By itself, a range goes the other way.
    event.preventDefault();
    if (sections.length === 1) {
      const target = current + step * Math.ceil(count / 10);
      ways.jump(Math.min(count - 1, Math.max(0, target)));
      return;
    }
    if (step < 0 && current > sectionStart) {
      ways.jump(sectionStart);
    } else if (sections[section + step]) {
      ways.jump(hang.sectionStart(section + step));
    }
  };

  return (
    <div className="wall-map">
      <p className="wall-map-words">
        <span className="wall-map-name">{name}</span>
        <span>{label}</span>
      </p>
      <div className="wall-map-strip">
        <MapSegments sections={sections} total={count} />
        <i className="wall-map-segment wall-map-here" style={segmentStyle(here)} />
        <i
          className="wall-map-marker"
          style={{ left: `${(current / Math.max(1, count - 1)) * 100}%` }}
        />
      </div>
      <input
        type="range"
        min={1}
        max={count}
        value={current + 1}
        aria-label={map.name}
        aria-valuetext={map.place(label, name)}
        onChange={(event) => goTo(event.target.valueAsNumber - 1)}
        onPointerDown={startPress}
        onKeyDown={jumpByPage}
      />
    </div>
  );
}
