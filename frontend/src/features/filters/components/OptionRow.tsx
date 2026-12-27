import { useId } from "react";
import CoverPicture from "./CoverPicture";
import type { Option } from "@/features/filters/lib/drawerOptions";
import { ChevronIcon, HeartIcon, SearchIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";

interface OptionRowProps<T> {
  option: Option<T>;
  onToggle: (value: T) => void;
  /** Go on to the options inside this one. */
  onOpen?: (value: T) => void;
  /** Whether the options inside this one are showing. */
  opened?: boolean;
  tabIndex?: number;
  onFocus?: () => void;
}

const SPOKEN_KIND = {
  favorite: " only",
  "saved-search": ", saved search",
} as const;

/** One option: a checkbox as wide as the row, and a way into what is inside. */
export default function OptionRow<T>({
  option,
  onToggle,
  onOpen,
  opened,
  tabIndex,
  onFocus,
}: OptionRowProps<T>) {
  const { name, detail, count, mark, cover, icon, opens, value } = option;
  const { works } = useMessages(sharedMessages);
  const countId = useId();
  const included = mark === "included";
  return (
    <>
      <label className="option-choice" data-mark={mark}>
        <input
          ref={(box) => {
            if (box) {
              box.indeterminate = mark === "partly";
            }
          }}
          type="checkbox"
          checked={mark === "on" || included}
          aria-label={`${name}${icon ? SPOKEN_KIND[icon] : ""}`}
          aria-describedby={countId}
          // Not really disabled, so that the keyboard can pass it.
          aria-disabled={included || undefined}
          tabIndex={tabIndex}
          onFocus={onFocus}
          onChange={() => {
            if (!included) {
              onToggle(value);
            }
          }}
        />
        <span className="option-box" aria-hidden="true">
          {mark !== "off" && (
            <svg
              viewBox="0 0 12 12"
              className="size-3"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.25"
            >
              <path d={mark === "partly" ? "M2 6h8" : "M1.500 6.500l3 3 6-7"} />
            </svg>
          )}
        </span>
        {cover !== undefined && <CoverPicture cover={cover} />}
        <span
          className="option-name"
          title={detail ? `${detail} / ${name}` : name}
        >
          <span className={detail ? "line-clamp-1" : "line-clamp-2"}>
            {name}
          </span>
          {detail && <span className="option-detail">{detail}</span>}
        </span>
        {icon === "favorite" && <HeartIcon filled={mark === "on"} />}
        {icon === "saved-search" && (
          <SearchIcon className="size-[15px]" label="Saved search" />
        )}
        <span className="option-count">{count.toLocaleString("en-GB")}</span>
        <span id={countId} hidden>
          {detail && `in ${detail}, `}
          {works(count)}
          {included && ", included with the folder around it"}
        </span>
      </label>
      {opens && onOpen && (
        <button
          type="button"
          className="option-open"
          aria-label={`Open ${name}`}
          aria-expanded={opened}
          tabIndex={tabIndex}
          onClick={() => onOpen(value)}
        >
          <ChevronIcon />
        </button>
      )}
    </>
  );
}
