import type { CSSProperties } from "react";

/** Where a frame passes: from the left of its stretch and from the top of the
 * wall, in percent, and whether it is turned upright. Its soft edge must not reach
 * out at the left, where nothing shows before the row starts over. */
type Place = [left: number, top: number, upright?: "upright"];

const NEAR: Place[] = [
  [3, 46, "upright"],
  [21, 7],
  [45, 66],
  [64, 5, "upright"],
  [81, 50],
];

const FAR: Place[] = [
  [4, 2],
  [17, 56],
  [39, 16, "upright"],
  [54, 34],
  [71, 60],
  [87, -4, "upright"],
];

/** The same stretch before, on, and after the wall. A row starts over once it has
 * moved one stretch, and then looks the same at both edges. */
const STRETCHES = [-1, 0, 1];

/** Frames come near the wall at different times, this many seconds apart. */
const SECONDS_APART = 13.7;

function Row({ distance, places }: { distance: "near" | "far"; places: Place[] }) {
  return (
    <div className="passing-row" data-distance={distance}>
      {STRETCHES.map((stretch) => (
        <div
          key={stretch}
          className="passing-stretch"
          style={{ "--stretch": stretch } as CSSProperties}
        >
          {places.map(([left, top, upright], index) => (
            <div
              key={left}
              className="passing-frame"
              data-upright={upright && ""}
              style={
                {
                  left: `${left}%`,
                  top: `${top}%`,
                  "--ahead": `${-SECONDS_APART * index}s`,
                } as CSSProperties
              }
            />
          ))}
        </div>
      ))}
    </div>
  );
}

/** The shadows of frames that are carried past the wall, behind the words on it,
 * while Artwall looks through the art for the first time. */
export default function PassingFrames() {
  return (
    <div className="passing-frames" aria-hidden="true">
      <Row distance="far" places={FAR} />
      <Row distance="near" places={NEAR} />
    </div>
  );
}
