import { useLayoutEffect, useRef, useState } from "react";
import type { FoundResult } from "@/lib/lookupApi";
import { withPrefix } from "@/lib/navigation/prefix";

interface ResultRowProps {
  result: FoundResult;
  chosen: boolean;
  onChoose: () => void;
}

/** A small picture, only there to recognize the artwork by. */
function ResultPicture({
  url,
  notShared,
}: {
  url: string | null;
  notShared: boolean;
}) {
  const [failed, setFailed] = useState(false);
  return (
    <span className="result-picture">
      {url && !failed ? (
        <img src={withPrefix(url)} alt="" loading="lazy" onError={() => setFailed(true)} />
      ) : (
        <span className="result-no-picture">
          {notShared ? "Picture not shared" : "No picture"}
        </span>
      )}
    </span>
  );
}

/** Something that a source found. Whether it is the artwork is up to the user. */
export default function ResultRow({
  result,
  chosen,
  onChoose,
}: ResultRowProps) {
  const { title, artist, year, source, link, picture_url: picture } = result;
  const rowRef = useRef<HTMLLIElement>(null);
  useLayoutEffect(() => {
    // What can be done with it takes room from the list.
    if (chosen) {
      rowRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [chosen]);
  const maker = [artist, year].filter(Boolean).join(", ");
  return (
    <li
      ref={rowRef}
      className="result-row"
      data-chosen={chosen || undefined}
    >
      <ResultPicture url={picture} notShared={result.picture_not_shared} />
      <div className="min-w-0">
        {/* Its ground is the whole row, except for the link. */}
        <button
          type="button"
          className="result-pick"
          aria-pressed={chosen}
          onClick={onChoose}
        >
          <b>{title ?? "Untitled"}</b>
          {maker && <span>{maker}</span>}
        </button>
        {link ? (
          <a
            href={link}
            target="_blank"
            rel="noopener noreferrer"
            className="result-link"
          >
            See it at {source}
            <span className="sr-only">
              : {title ?? "Untitled"}, opens in a new tab
            </span>
          </a>
        ) : (
          <span className="result-source">{source}</span>
        )}
      </div>
    </li>
  );
}
