import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import { flushSync } from "react-dom";
import type { Option } from "@/features/filters/lib/drawerOptions";
import { layOutOptions } from "@/features/filters/lib/optionLayout";
import OptionRow from "./OptionRow";
import { useElementSize } from "@/hooks/useElementSize";
import { glideWithWheel } from "@/lib/wheelGlide";

interface OptionListProps<T> {
  label: string;
  options: Option<T>[];
  rowHeight: number;
  onToggle: (value: T) => void;
  /** Show the options inside one, or hide them again. */
  onOpen?: (value: T) => void;
  /** Go on to the options inside one with the keyboard. */
  onEnter?: (value: T) => void;
  /** The option whose inside is showing. */
  openedId?: string;
  /** Go back to the options around these. */
  onLeave?: () => void;
  /** Where to start, instead of at the first option. */
  startId?: string;
}

/**
 * Any number of options, in as many columns as fit. Only those near the screen are
 * in the page. The list is one stop for Tab, and the arrow keys move inside it.
 */
export default function OptionList<T>({
  label,
  options,
  rowHeight,
  onToggle,
  onOpen,
  onEnter,
  openedId,
  onLeave,
  startId,
}: OptionListProps<T>) {
  const [scroller, setScroller] = useState<HTMLElement | null>(null);
  const size = useElementSize(scroller);
  const [activeId, setActiveId] = useState(startId);
  // The first column or row on the screen.
  const [first, setFirst] = useState(0);
  const startedRef = useRef(false);

  const layout = layOutOptions(options.length, size, rowHeight);
  const { sideways, rows, step, fitting } = layout;
  const perStep = sideways ? rows : 1;
  const found = options.findIndex(({ id }) => id === activeId);
  const active = Math.max(0, found);

  useEffect(
    () => (scroller && sideways ? glideWithWheel(scroller) : undefined),
    [scroller, sideways],
  );

  const bringIntoView = (index: number) => {
    if (!scroller) {
      return;
    }
    const side = sideways ? "scrollLeft" : "scrollTop";
    const start = Math.floor(index / perStep) * step;
    const end = start + (sideways ? layout.columnWidth : rowHeight);
    const screen = sideways ? size.width : size.height;
    scroller[side] = Math.min(start, Math.max(end - screen, scroller[side]));
  };

  // Start at the option that was asked for, as soon as the list has a size.
  useLayoutEffect(() => {
    if (!startedRef.current && size.height > 0) {
      startedRef.current = true;
      if (found > 0) {
        bringIntoView(found);
      }
    }
  });

  const focusOption = (index: number) => {
    const target = Math.min(options.length - 1, Math.max(0, index));
    flushSync(() => setActiveId(options[target]?.id));
    bringIntoView(target);
    scroller
      ?.querySelector<HTMLElement>("input[tabindex='0']")
      ?.focus({ preventScroll: true });
  };

  const goInside = () => {
    const option = options[active];
    if (option?.opens && onEnter) {
      onEnter(option.value);
    } else if (sideways && active + rows < options.length) {
      focusOption(active + rows);
    }
  };
  const goBack = () => {
    if (sideways && active >= rows) {
      focusOption(active - rows);
    } else {
      onLeave?.();
    }
  };
  const keys: Record<string, () => void> = {
    ArrowDown: () => focusOption(active + 1),
    ArrowUp: () => focusOption(active - 1),
    ArrowRight: goInside,
    ArrowLeft: goBack,
    Home: () => focusOption(0),
    End: () => focusOption(options.length - 1),
    PageDown: () => focusOption(active + perStep * fitting),
    PageUp: () => focusOption(active - perStep * fitting),
  };
  const handleKey = (event: KeyboardEvent) => {
    const action = keys[event.key];
    const modified = event.altKey || event.ctrlKey || event.metaKey;
    if (action && !modified) {
      event.preventDefault();
      action();
    }
  };

  // One more on either side, and more where a finger scrolls fast. The active
  // option stays in the page, so that Tab finds it.
  const spare = sideways ? 1 : 4;
  const shown = new Set([active]);
  const end = Math.min(options.length, (first + fitting + 1 + spare) * perStep);
  for (let i = Math.max(0, first - spare) * perStep; i < end; i += 1) {
    shown.add(i);
  }

  return (
    <div
      ref={setScroller}
      className={`option-scroller ${sideways ? "option-scroller-sideways" : ""}`}
      onScroll={({ currentTarget: { scrollLeft, scrollTop } }) =>
        setFirst(Math.floor((sideways ? scrollLeft : scrollTop) / step))
      }
    >
      <ul
        role="list"
        aria-label={label}
        className="option-list"
        style={
          sideways
            ? { width: layout.length, height: rows * rowHeight }
            : { height: layout.length }
        }
        onKeyDown={handleKey}
      >
        {size.width > 0 &&
          [...shown]
            .sort((a, b) => a - b)
            .flatMap((index) => {
              const option = options[index];
              if (!option) {
                return [];
              }
              const column = Math.floor(index / rows);
              return (
                <li
                  key={option.id}
                  className="option"
                  aria-setsize={options.length}
                  aria-posinset={index + 1}
                  style={{
                    top: (index - column * rows) * rowHeight,
                    left: column * step,
                    width: layout.columnWidth,
                    height: rowHeight,
                  }}
                >
                  <OptionRow<T>
                    option={option}
                    onToggle={onToggle}
                    onOpen={
                      onOpen &&
                      ((value: T) => {
                        setActiveId(option.id);
                        onOpen(value);
                      })
                    }
                    opened={option.id === openedId}
                    tabIndex={index === active ? 0 : -1}
                    onFocus={() => setActiveId(option.id)}
                  />
                </li>
              );
            })}
      </ul>
    </div>
  );
}
