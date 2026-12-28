import { useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf, refusedFields, whyRefused } from "@/lib/requestErrors";
import { nameKey } from "@/lib/searchText";
import { inPlainWords } from "@/lib/told";
import {
  addEntry,
  bringBackStarterLists,
  describeEntry,
  removeEntry,
  removeUnused,
  renameEntry,
  type ListEntry,
  type ListName,
  type Lists,
} from "./api";
import EntryForm from "./EntryForm";
import ListNames from "./ListNames";
import type { Question } from "./en";
import ListQuestion from "./ListQuestion";
import ListTabs from "./ListTabs";
import { messages, type ListWords } from "./messages";
import ProposalProgress from "./ProposalProgress";
import ProposalReview from "./ProposalReview";
import ProposeOffer from "./ProposeOffer";
import { addSuggestion, confirmProposal } from "./proposalApi";
import Suggestions from "./Suggestions";
import { useLists } from "./useLists";
import type { ProposingState } from "./useProposing";
import { placeOf, placeToAdd, useRefused, type Typed } from "./useRefused";

/** A question with what to do when the user says yes. */
interface Asked {
  question: (questions: ListWords["questions"]) => Question;
  confirm: () => void;
}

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
  // The key of the chosen entry of each list; the first one until a user chooses.
  const [chosen, setChosen] = useState<Partial<Record<ListName, string>>>({});
  const [asked, setAsked] = useState<Asked | null>(null);
  // Starts the form of the entry over, after a question about its name.
  const [formRound, setFormRound] = useState(0);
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

  const entries = lists[list];
  const entry =
    entries.find(({ name }) => nameKey(name) === chosen[list]) ?? entries[0];
  const choose = (name: string) =>
    setChosen((latest) => ({ ...latest, [list]: nameKey(name) }));
  const ask = (question: Asked["question"], confirm: () => void) =>
    setAsked({ question, confirm });
  const change = async (
    request: () => Promise<Lists>,
    { then, typed }: { then?: () => void; typed?: Typed } = {},
  ) => {
    setAsked(null);
    const saved = await state.change(request, (error) => {
      const told = typed && refusedFields(error)[typed.field];
      if (told) {
        refused.keep(typed.place, { typed: typed.text, told, error });
      }
    });
    if (saved) {
      if (typed) {
        refused.forget(typed.place);
      }
      then?.();
    }
    return saved;
  };

  /** What was refused is not in its field any more, so nothing tells of it either. */
  const forget = (place: string) => {
    if (refused.at(place)?.error === state.changeError) {
      state.forgetError();
    }
    refused.forget(place);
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
      void change(() => renameEntry(list, from.name, to, false), {
        then: follow,
        typed: { text: to, place: placeOf(list, from, "name"), field: "to" },
      });
      return;
    }
    forget(placeOf(list, from, "name"));
    ask((questions) => questions.combine(from, other), () =>
      void change(() => renameEntry(list, from.name, other.name, true), {
        then: follow,
      }),
    );
  };

  const refusedHere = {
    add: refused.at(placeToAdd(list)),
    name: entry && refused.at(placeOf(list, entry, "name")),
    description: entry && refused.at(placeOf(list, entry, "description")),
  };
  // Below everything stands only what no field tells.
  const isTold = Object.values(refusedHere).some(
    (one) => one !== undefined && one.error === state.changeError,
  );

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
      <ListTabs
        label={words.lists}
        shown={list}
        onShow={(name) => {
          setList(name);
          setAsked(null);
        }}
      />
      <div className="lists-columns" aria-busy={state.changing}>
        <ListNames
          key={list}
          list={list}
          entries={entries}
          chosen={entry ? nameKey(entry.name) : null}
          onChoose={({ name }) => choose(name)}
          onAdd={(name) =>
            change(() => addEntry(list, name), {
              then: () => choose(name),
              typed: { text: name, place: placeToAdd(list), field: "name" },
            })
          }
          refused={refusedHere.add}
          onScratch={() =>
            ask(
              (questions) =>
                questions.fromScratch(
                  list,
                  entries.filter(({ count }) => !count).length,
                ),
              () => void change(() => removeUnused(list)),
            )
          }
          onStarter={() => void change(bringBackStarterLists)}
        />
        {entry && (
          <EntryForm
            key={`${list} ${nameKey(entry.name)} ${formRound}`}
            list={list}
            entry={entry}
            onRename={(to) => rename(entry, to)}
            onDescribe={(description) =>
              void change(
                () => describeEntry(list, entry.name, { description }),
                {
                  typed: {
                    text: description,
                    place: placeOf(list, entry, "description"),
                    field: "description",
                  },
                },
              )
            }
            refused={refusedHere}
            onForget={(field) => forget(placeOf(list, entry, field))}
            onSwitch={(curatorMayUse) =>
              void change(() =>
                describeEntry(list, entry.name, {
                  curator_may_use: curatorMayUse,
                }),
              )
            }
            onRemove={() =>
              ask((questions) => questions.remove(list, entry), () =>
                void change(() => removeEntry(list, entry.name)),
              )
            }
          />
        )}
      </div>
      <Suggestions
        list={list}
        suggestions={proposing.waiting?.suggestions[list] ?? []}
        onAdd={({ name }) =>
          void change(() => addSuggestion(list, name), {
            then: () => proposing.added(list, name),
          })
        }
        onDismiss={({ name }) => proposing.dismissSuggestion(list, name)}
      />
      {asked && (
        <ListQuestion
          question={asked.question(words.questions)}
          onConfirm={asked.confirm}
          onCancel={() => {
            setAsked(null);
            setFormRound((round) => round + 1);
          }}
        />
      )}
      {problem && !isTold && (
        <p className="lists-problem" role="alert">
          {problem}
        </p>
      )}
    </>
  );
}
