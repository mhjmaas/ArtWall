import { useEffect, useRef, useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { refusedFields } from "@/lib/requestErrors";
import { nameKey } from "@/lib/searchText";
import {
  addEntry,
  bringBackStarterLists,
  combineEntries,
  describeEntry,
  keepBoth,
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
import SameNames from "./SameNames";
import { messages, type ListWords } from "./messages";
import { addSuggestion } from "@/features/lists/proposing/api";
import Suggestions from "@/features/lists/proposing/Suggestions";
import type { ChosenEntries } from "./useChosen";
import type { ListsState } from "./useLists";
import type { ProposingState } from "@/features/lists/proposing/useProposing";
import {
  placeOf,
  placeToAdd,
  type RefusedTexts,
  type Typed,
  type TypedText,
} from "./useRefused";

/** A question with what to do when the user says yes. */
interface Asked {
  question: (questions: ListWords["questions"]) => Question;
  confirm: () => void;
}

interface ListsEditorProps {
  state: ListsState;
  lists: Lists;
  /** The one that shows. */
  list: ListName;
  onShow: (list: ListName) => void;
  chosen: ChosenEntries;
  refused: RefusedTexts;
  proposing: ProposingState;
  /** What went wrong last, unless a field tells it. */
  problem: string | null;
}

/** One list at a time, with its names, the chosen entry, and what waits for the user. */
export default function ListsEditor({
  state,
  lists,
  list,
  onShow,
  chosen,
  refused,
  proposing,
  problem,
}: ListsEditorProps) {
  const words = useMessages(messages);
  const { served } = useLanguage();
  const [asked, setAsked] = useState<Asked | null>(null);
  // Starts the form of the entry over, after a question about its name.
  const [formRound, setFormRound] = useState(0);
  const columnsRef = useRef<HTMLDivElement>(null);
  const sameNamesRef = useRef<HTMLDivElement>(null);
  // How often a question was answered that is gone since.
  const [answers, setAnswers] = useState(0);
  const answered = () => setAnswers((count) => count + 1);

  // The focus was on the answer. It goes on to the next pair of one name, or to the entry
  // that is chosen now.
  useEffect(() => {
    if (answers === 0 || document.activeElement !== document.body) {
      return;
    }
    const next =
      sameNamesRef.current ??
      columnsRef.current?.querySelector<HTMLElement>(
        ".list-names [aria-pressed=true], .list-add",
      );
    // Only the keyboard has to see where it is. A click leaves the page where it was.
    next?.focus({ preventScroll: true });
    if (next?.matches(":focus-visible")) {
      next.scrollIntoView({ block: "nearest" });
    }
  }, [answers]);
  const entries = lists[list];
  const entry = chosen.of(list, entries);
  // One pair at a time. Combining or keeping them brings the next.
  const newer = entries.find(({ combine_into }) => combine_into !== null);
  const older = entries.find(({ id }) => id === newer?.combine_into);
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
      <ListTabs
        label={words.lists}
        shown={list}
        onShow={(name) => {
          onShow(name);
          setAsked(null);
        }}
      />
      <div
        ref={columnsRef}
        className="lists-columns"
        aria-busy={state.changing}
      >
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
                void change(() => removeEntry(list, entry)).then(answered),
              )
            }
          />
        )}
      </div>
      {newer && older && (
        <SameNames
          ref={sameNamesRef}
          key={`${older.id} ${newer.id}`}
          list={list}
          older={older}
          newer={newer}
          busy={state.changing}
          onCombine={() =>
            void change(() => combineEntries(list, newer, older), {
              then: () => chosen.choose(list, older),
            }).then(answered)
          }
          onKeepBoth={() =>
            void change(() => keepBoth(list, newer, older)).then(answered)
          }
        />
      )}
      <Suggestions
        list={list}
        suggestions={proposing.waiting?.suggestions[list] ?? []}
        onAdd={({ first_name: name }) =>
          void change(() => addSuggestion(list, name), {
            then: () => proposing.added(list, name),
          })
        }
        onDismiss={({ first_name: name }) => proposing.dismissSuggestion(list, name)}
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
