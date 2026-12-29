import ConnectionBox from "@/components/ConnectionBox";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "./language/messages";
import { linkWords, type ModelLink } from "./modelLink";

interface ModelConnectionProps {
  /** Names the words, for the field that they are about. */
  wordsId: string;
  link: ModelLink;
  onTryAgain: () => void;
}

/** Whether Artwall is connected to the address, and what to do when it is not. */
export default function ModelConnection({
  wordsId,
  link,
  onTryAgain,
}: ModelConnectionProps) {
  const { title, more } = linkWords(
    link,
    useMessages(messages),
    useMessages(sharedMessages),
  );
  return (
    <ConnectionBox
      state={link.state}
      title={title}
      more={more}
      wordsId={wordsId}
      onTryAgain={onTryAgain}
    />
  );
}
