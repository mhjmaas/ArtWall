import { useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf, refusedFields, whyRefused } from "@/lib/requestErrors";
import { nameKey } from "@/lib/searchText";
import { inPlainWords } from "@/lib/told";
import {
  addEntry,
  bringBackStarterLists,
  combineEntries,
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
import { useChosen } from "./useChosen";
import { useLists } from "./useLists";
import type { ProposingState } from "./useProposing";
import { placeOf, placeToAdd, useRefused, type Typed, type TypedText } from "./useRefused";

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
  const { served } = useLanguage();
  const state = useLists();
  const refused = useRefused();
  const [list, setList] = useState<ListName>("styles");
  const chosen = useChosen();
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
  const entry = chosen.of(list, entries);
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
        refused.keep(typed.place, {
          typed: typed.text,
          language: typed.language,
          told,
          error,
        });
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

  const add = (name: string) => {
    let added: ListEntry | undefined;
    return change(
      async () => {
        const found = await addEntry(list, name);
        added = found[list].find((one) => nameKey(one.name) === nameKey(name));
        return found;
      },
      {
        then: () => added && chosen.choose(list, added),
        typed: {
          text: name,
          language: served,
          place: placeToAdd(list),
          field: "name",
        },
      },
    );
  };

  const rename = (
    from: ListEntry,
    { text: to, language }: TypedText,
  ): Promise<boolean> => {
    // The names that show are not those of the language that it was typed in, once
    // Artwall was switched meanwhile. The server then tells of one that is taken.
    const other = entries.find(
      ({ name }) =>
        language === served &&
        nameKey(name) === nameKey(to) && nameKey(name) !== nameKey(from.name),
    );
    const follow = () => chosen.follow(list, from, other ?? from);
    if (!other) {
      return change(() => renameEntry(list, from, to, language), {
        then: follow,
        typed: {
          text: to,
          language,
          place: placeOf(list, from, "name"),
          field: "to",
        },
      });
    }
    forget(placeOf(list, from, "name"));
    ask((questions) => questions.combine(from, other), () =>
      void change(() => combineEntries(list, from, other), {
        then: follow,
      }),
    );
    return Promise.resolve(false);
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
          chosen={entry?.id ?? null}
          onChoose={(one) => chosen.choose(list, one)}
          onAdd={add}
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
            key={`${list} ${entry.id} ${formRound}`}
            list={list}
            entry={entry}
            onRename={(to) => rename(entry, to)}
            onDescribe={({ text, language }) =>
              change(
                () =>
                  describeEntry(list, entry, { description: text, language }),
                {
                  typed: {
                    text,
                    language,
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
                describeEntry(list, entry, {
                  curator_may_use: curatorMayUse,
                }),
              )
            }
            onRemove={() =>
              ask((questions) => questions.remove(list, entry), () =>
                void change(() => removeEntry(list, entry)),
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
