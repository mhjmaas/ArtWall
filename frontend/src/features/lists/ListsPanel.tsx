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
import { useLists } from "./useLists";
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

/**
 * The styles, tags, and collections, one list at a time, and the chosen entry. They
 * load each time the panel opens, so that they count what changed meanwhile.
 */
export default function ListsPanel() {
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
      {state.changeError && (
        <p className="lists-problem" role="alert">
          {state.changeError}
        </p>
      )}
    </>
  );
}
