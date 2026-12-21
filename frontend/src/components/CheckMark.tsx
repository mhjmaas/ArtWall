/** A box that is checked when something is done or passed. */
export default function CheckMark({ checked }: { checked: boolean }) {
  return (
    <span className="check-box" aria-hidden="true">
      {checked && (
        <svg
          width="12"
          height="12"
          viewBox="0 0 12 12"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.4"
        >
          <path d="M1.5 6.5l3 3 6-7" />
        </svg>
      )}
    </span>
  );
}
