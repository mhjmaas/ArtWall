import Logo from "@/components/Logo";
import type { Place } from "@/lib/hangGroups";

interface PaintedLogoProps {
  place: Place;
  origin: number;
}

/** The logo at the start of the wall, which moves away with the art. */
export default function PaintedLogo({
  place: { x, y, width, height },
  origin,
}: PaintedLogoProps) {
  return (
    <div
      className="hung-words hung-logo"
      style={{ left: x - origin, top: y, width, height }}
      // Tells it apart on another hang, as the sections do.
      data-section="logo"
    >
      <Logo place="wall" />
    </div>
  );
}
