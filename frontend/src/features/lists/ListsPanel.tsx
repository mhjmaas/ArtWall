import { useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf, whyRefused } from "@/lib/requestErrors";
import { inPlainWords } from "@/lib/told";
import type { ListName } from "./api";
import ListsEditor from "./ListsEditor";
import { messages } from "./messages";
import ProposalProgress from "@/features/lists/proposing/ProposalProgress";
import ProposalReview from "@/features/lists/proposing/ProposalReview";
import ProposeOffer from "@/features/lists/proposing/ProposeOffer";
import { confirmProposal } from "@/features/lists/proposing/api";
import { useChosen } from "./useChosen";
import { useLists } from "./useLists";
import type { ProposingState } from "@/features/lists/proposing/useProposing";
import { useRefused } from "./useRefused";

/** What the buttons about the Curator's suggestion say. */
export interface ProposalWords {
  offer: string;
  stop: string;
  /** What puts the suggestion aside. */
  keep: string;
}

interface ListsPanelProps {
  /** A model is connected, so that the Curator can suggest lists. */
  canAsk: boolean;
  /** The Curator's suggestion, which the page around may follow too. */
  proposing: ProposingState;
  /** Other words, such as for the first-time setup. */
  proposalWords?: ProposalWords;
  /** The Curator's suggestion was used. */
  onUsed?: () => void;
}

/**
 * The styles, tags, and collections, one list at a time, and the chosen entry. They
 * load each time the panel opens, so that they count what changed meanwhile. With a
 * model, the Curator suggests lists, which take the panel until the user decides.
 */
export default function ListsPanel({
  canAsk,
  proposing,
  proposalWords,
  onUsed,
}: ListsPanelProps) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const { offer, stop, keep } = proposalWords ?? words.asking;
  const state = useLists();
  const refused = useRefused();
  const [list, setList] = useState<ListName>("styles");
  const chosen = useChosen();
  const { lists } = state;

  if (!lists) {
    return state.loadError ? (
      <div className="lists-problem" role="alert">
        <p>{words.notLoaded(reasonOf(state.loadError, shared))}</p>
        <button type="button" className="button" onClick={state.reload}>
          {shared.tryAgain}
        </button>
      </div>
    ) : (
      <p role="status">{words.loading}</p>
    );
  }

  const problem = state.changeError
    ? words.notSaved(whyRefused(state.changeError, shared))
    : proposing.problem;
  if (proposing.status?.running) {
    return (
      <ProposalProgress
        status={proposing.status}
        stopLabel={stop}
        onStop={proposing.stop}
      />
    );
  }
  const proposal = proposing.waiting?.proposal;
  if (proposal) {
    return (
      <ProposalReview
        // A new suggestion starts the review over.
        key={JSON.stringify(proposal)}
        proposal={proposal}
        onUse={(chosen) =>
          void state.change(() => confirmProposal(chosen)).then((saved) => {
            if (saved) {
              proposing.used();
              onUsed?.();
            }
          })
        }
        keepLabel={keep}
        onKeep={proposing.dismiss}
        problem={problem}
      />
    );
  }

  return (
    <>
      {canAsk && (
        <ProposeOffer
          label={offer}
          onStart={proposing.start}
        />
      )}
      {proposing.ended && (
        <p className="proposal-ended" role="status">
          {inPlainWords(proposing.ended.message, shared)}
        </p>
      )}
      <ListsEditor
        state={state}
        lists={lists}
        list={list}
        onShow={setList}
        chosen={chosen}
        refused={refused}
        proposing={proposing}
        problem={problem}
      />
    </>
  );
}
