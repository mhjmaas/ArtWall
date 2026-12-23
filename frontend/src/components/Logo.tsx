/** Where the logo is: on the ledge, painted on the wall among the art, or painted in
 * the corner of a page that has no art. */
type LogoPlace = "ledge" | "wall" | "corner";

const CLASS_NAMES: Record<LogoPlace, string> = {
  ledge: "logo",
  wall: "logo logo-painted",
  corner: "logo logo-painted logo-corner",
};

interface LogoProps {
  place?: LogoPlace;
  className?: string;
}

/** The logo, as high as its place makes it. */
export default function Logo({ place = "ledge", className = "" }: LogoProps) {
  return (
    <span
      className={`${CLASS_NAMES[place]} ${className}`}
      role="img"
      aria-label="Artwall"
    />
  );
}
