/** The logo, as high as its class name or the ledge makes it. Painted, it is on the
 * wall of a page that has no art, where the window has room for it. */
export default function Logo({ painted = false }: { painted?: boolean }) {
  return (
    <span
      className={painted ? "logo logo-painted" : "logo"}
      role="img"
      aria-label="Artwall"
    />
  );
}
