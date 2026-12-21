interface ProposeOfferProps {
  /** What the button says: "Ask the Curator for suggestions" on the lists, and
   * "Let the Curator suggest lists" in the first-time setup. */
  label: string;
  onStart: () => void;
}

/** Offers to let the Curator suggest lists that fit the art. Only with a model. */
export default function ProposeOffer({ label, onStart }: ProposeOfferProps) {
  return (
    <div className="proposal-note proposal-offer">
      <p>
        <b>Your model can suggest lists that fit your art.</b> It looks through your
        folders and pictures first.
      </p>
      <button type="button" className="button button-filled" onClick={onStart}>
        {label}
      </button>
    </div>
  );
}
