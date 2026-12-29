import { useMessages } from "@/hooks/useMessages";
import { LIST_NAMES, type ListName } from "./api";
import { messages } from "./messages";

interface ListTabsProps {
  label: string;
  shown: ListName;
  onShow: (list: ListName) => void;
}

/** Chooses one of the lists: the styles, the tags, or the collections. */
export default function ListTabs({ label, shown, onShow }: ListTabsProps) {
  const { names } = useMessages(messages);
  return (
    <div className="lists-tabs" role="group" aria-label={label}>
      {LIST_NAMES.map((list) => (
        <button
          key={list}
          type="button"
          aria-pressed={list === shown}
          onClick={() => onShow(list)}
        >
          {names[list]}
        </button>
      ))}
    </div>
  );
}
