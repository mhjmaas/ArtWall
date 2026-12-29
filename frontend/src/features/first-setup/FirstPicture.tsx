import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "./messages";
import StepPanel from "./StepPanel";

/** The step with the folders without any art: the two ways to get the first picture. */
export default function FirstPicture({ onAdd }: { onAdd: () => void }) {
  const { addPicture } = useMessages(sharedMessages).wall;
  const { firstPicture, noPictures } = useMessages(messages);
  const { fromDevice, fromFolder } = firstPicture;
  return (
    <StepPanel title={firstPicture.title}>
      <ul className="first-ways">
        <li>
          <div>
            <h3>{fromDevice.title}</h3>
            <p>{fromDevice.text}</p>
          </div>
          <button
            type="button"
            className="button button-filled"
            onClick={onAdd}
          >
            {addPicture}
          </button>
        </li>
        <li>
          <div>
            <h3>{fromFolder.title}</h3>
            <p>{fromFolder.text}</p>
          </div>
          <p role="status">{noPictures}</p>
        </li>
      </ul>
      <p className="first-warning">
        {firstPicture.expected((words) => (
          <b>{words}</b>
        ))}
      </p>
    </StepPanel>
  );
}
