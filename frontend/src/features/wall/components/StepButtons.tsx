import { CLOSEST, FURTHEST, isRows, type Rows } from "@/lib/hangGroups";
import IconButton from "@/components/IconButton";
import { messages } from "@/features/wall/messages";
import { useMessages } from "@/hooks/useMessages";

interface StepButtonsProps {
  rows: Rows;
  onStep: (rows: Rows) => void;
}

/** Change how much of the wall the screen shows, one row at a time. */
export default function StepButtons({ rows, onStep }: StepButtonsProps) {
  const { steps } = useMessages(messages);
  const step = (next: number) => {
    if (isRows(next)) {
      onStep(next);
    }
  };
  return (
    <>
      <IconButton
        name={steps.closer}
        unavailable={rows === CLOSEST}
        onPress={() => step(rows - 1)}
        size={22}
      >
        <path d="M2 4.5h18v13H2z" />
      </IconButton>
      <IconButton
        name={steps.back}
        unavailable={rows === FURTHEST}
        onPress={() => step(rows + 1)}
        size={22}
      >
        <path d="M2 4h7v5H2zM13 4h7v5h-7zM2 13h7v5H2zM13 13h7v5h-7z" />
      </IconButton>
    </>
  );
}
