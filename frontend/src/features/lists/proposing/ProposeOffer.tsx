import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/lists/messages";

interface ProposeOfferProps {
  /** What the button says: "Ask the Curator for suggestions" on the lists, and
   * "Let the Curator suggest lists" in the first-time setup. */
  label: string;
  onStart: () => void;
}

/** Offers to let the Curator suggest lists that fit the art. Only with a model. */
export default function ProposeOffer({ label, onStart }: ProposeOfferProps) {
  const { asking } = useMessages(messages);
  return (
    <div className="proposal-note proposal-offer">
      <p>
        <b>{asking.canSuggest}</b> {asking.how}
      </p>
      <button type="button" className="button button-filled" onClick={onStart}>
        {label}
      </button>
    </div>
  );
}
