/** Where options stand in a list of any length, worked out from its size. */

interface ListSize {
  width: number;
  height: number;
}

// The narrowest column, and the space between two.
const COLUMN_WIDTH = 244;
const COLUMN_GAP = 28;
// How much of the next column shows when there are more than fit.
const PEEK = 40;

interface OptionLayout {
  /** Columns that go on sideways, or one column that goes on down. */
  sideways: boolean;
  /** Options below each other before the next column starts. */
  rows: number;
  columnWidth: number;
  /** From the start of one column, or row, to the next. */
  step: number;
  /** How many columns, or rows, fit on the screen. */
  fitting: number;
  /** The whole length of the list. */
  length: number;
}

export function layOutOptions(
  count: number,
  { width, height }: ListSize,
  rowHeight: number,
): OptionLayout {
  const columns = Math.floor((width + COLUMN_GAP) / (COLUMN_WIDTH + COLUMN_GAP));
  if (columns < 2) {
    return {
      sideways: false,
      rows: count,
      columnWidth: width,
      step: rowHeight,
      fitting: Math.max(1, Math.floor(height / rowHeight)),
      length: count * rowHeight,
    };
  }
  const rows = Math.max(1, Math.floor(height / rowHeight));
  const needed = Math.ceil(count / rows);
  const step =
    needed > columns ? (width - PEEK) / columns : (width + COLUMN_GAP) / columns;
  return {
    sideways: true,
    rows,
    columnWidth: step - COLUMN_GAP,
    step,
    fitting: columns,
    length: needed * step - COLUMN_GAP,
  };
}
