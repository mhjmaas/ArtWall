import { useState } from "react";
import { nameKey } from "@/lib/searchText";
import {
  addEntry,
  bringBackStarterLists,
  describeEntry,
  LIST_NAMES,
  removeEntry,
  removeUnused,
  renameEntry,
  type ListEntry,
  type ListName,
  type Lists,
} from "./api";
import EntryForm from "./EntryForm";
import ListNames from "./ListNames";
import ListQuestion from "./ListQuestion";
import ProposalProgress from "./ProposalProgress";
import ProposalReview from "./ProposalReview";
import ProposeOffer from "./ProposeOffer";
import { addSuggestion, confirmProposal } from "./proposalApi";
import Suggestions from "./Suggestions";
import { useLists } from "./useLists";
import type { ProposingState } from "./useProposing";
import {
  combineQuestion,
  LIST_WORDS,
  removeQuestion,
  scratchQuestion,
  type Question,
} from "./wording";

/** A question with what to do when the user says yes. */
interface Asked {
  question: Question;
  confirm: () => void;
}

/** What the buttons about the Curator's suggestion say. */
export interface ProposalWords {
  offer: string;
  stop: string;
  /** What puts the suggestion aside. */
  keep: string;
}

const LATER_WORDS: ProposalWords = {
  offer: "Ask the Curator for suggestions",
  stop: "Stop, and keep the lists",
  keep: "Keep the lists as they are",
};

interface ListsPanelProps {
  /** A model is connected, so that the Curator can suggest lists. */
  canAsk: boolean;
  /** The Curator's suggestion, which the page around may follow too. */
  proposing: ProposingState;
  /** Other words, such as for the first-time setup. */
  words?: ProposalWords;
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
  words = LATER_WORDS,
  onUsed,
}: ListsPanelProps) {
  const state = useLists();
  const [list, setList] = useState<ListName>("styles");
  // The key of the chosen entry of each list; the first one until a user chooses.
  const [chosen, setChosen] = useState<Partial<Record<ListName, string>>>({});
  const [asked, setAsked] = useState<Asked | null>(null);
  // Starts the form of the entry over, after a question about its name.
  const [formRound, setFormRound] = useState(0);
  const { lists } = state;

  if (!lists) {
    return state.loadError ? (
      <div className="lists-problem" role="alert">
        <p>The lists could not be loaded. {state.loadError}</p>
        <button type="button" className="button" onClick={state.reload}>
          Try again
        </button>
      </div>
    ) : (
      <p role="status">Loading the lists…</p>
    );
  }

  if (proposing.status?.running) {
    return (
      <ProposalProgress
        status={proposing.status}
        stopLabel={words.stop}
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
        keepLabel={words.keep}
        onKeep={proposing.dismiss}
        problem={state.changeError ?? proposing.problem}
      />
    );
  }

  const entries = lists[list];
  const entry =
    entries.find(({ name }) => nameKey(name) === chosen[list]) ?? entries[0];
  const choose = (name: string) =>
    setChosen((latest) => ({ ...latest, [list]: nameKey(name) }));
  const ask = (question: Question, confirm: () => void) =>
    setAsked({ question, confirm });
  const change = (request: () => Promise<Lists>, then?: () => void) => {
    setAsked(null);
    void state.change(request).then((saved) => {
      if (saved) {
        then?.();
      }
    });
  };

  const rename = (from: ListEntry, to: string) => {
    const other = entries.find(
      ({ name }) =>
        nameKey(name) === nameKey(to) && nameKey(name) !== nameKey(from.name),
    );
    // The chosen entry follows its new name, unless the user chose another.
    const follow = () =>
      setChosen((latest) =>
        latest[list] === undefined || latest[list] === nameKey(from.name)
          ? { ...latest, [list]: nameKey(other?.name ?? to) }
          : latest,
      );
    if (!other) {
      change(() => renameEntry(list, from.name, to, false), follow);
      return;
    }
    ask(combineQuestion(from, other), () =>
      change(() => renameEntry(list, from.name, other.name, true), follow),
    );
  };

  return (
    <>
      {canAsk && (
        <ProposeOffer
          label={words.offer}
          onStart={proposing.start}
        />
      )}
      {proposing.ended && (
        <p className="proposal-ended" role="status">
          {proposing.ended.message}
        </p>
      )}
      <div className="lists-tabs" role="group" aria-label="Lists">
        {LIST_NAMES.map((name) => (
          <button
            key={name}
            type="button"
            aria-pressed={name === list}
            onClick={() => {
              setList(name);
              setAsked(null);
            }}
          >
            {LIST_WORDS[name].name}
          </button>
        ))}
      </div>
      <div className="lists-columns" aria-busy={state.changing}>
        <ListNames
          key={list}
          list={list}
          entries={entries}
          chosen={entry ? nameKey(entry.name) : null}
          onChoose={({ name }) => choose(name)}
          onAdd={(name) => change(() => addEntry(list, name), () => choose(name))}
          onScratch={() =>
            ask(
              scratchQuestion(list, entries.filter(({ count }) => !count).length),
              () => change(() => removeUnused(list)),
            )
          }
          onStarter={() => change(bringBackStarterLists)}
        />
        {entry && (
          <EntryForm
            key={`${list} ${nameKey(entry.name)} ${formRound}`}
            list={list}
            entry={entry}
            onRename={(to) => rename(entry, to)}
            onDescribe={(description) =>
              change(() => describeEntry(list, entry.name, { description }))
            }
            onSwitch={(curatorMayUse) =>
              change(() =>
                describeEntry(list, entry.name, {
                  curator_may_use: curatorMayUse,
                }),
              )
            }
            onRemove={() =>
              ask(removeQuestion(list, entry), () =>
                change(() => removeEntry(list, entry.name)),
              )
            }
          />
        )}
      </div>
      <Suggestions
        list={list}
        suggestions={proposing.waiting?.suggestions[list] ?? []}
        onAdd={({ name }) =>
          change(
            () => addSuggestion(list, name),
            () => proposing.added(list, name),
          )
        }
        onDismiss={({ name }) => proposing.dismissSuggestion(list, name)}
      />
      {asked && (
        <ListQuestion
          question={asked.question}
          onConfirm={asked.confirm}
          onCancel={() => {
            setAsked(null);
            setFormRound((round) => round + 1);
          }}
        />
      )}
      {(state.changeError ?? proposing.problem) && (
        <p className="lists-problem" role="alert">
          {state.changeError ?? proposing.problem}
        </p>
      )}
    </>
  );
}
