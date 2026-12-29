import { useLayoutEffect, useRef, useState } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { refusals } from "@/lib/requestErrors";
import { nameKey, tidyName } from "@/lib/searchText";
import { markedRows, refusedRows } from "./refusedRows";
import { byList, type ListName } from "@/features/lists/api";
import ListTabs from "@/features/lists/ListTabs";
import ListQuestion from "@/features/lists/ListQuestion";
import ProposalRow, { type ReviewedEntry } from "./ProposalRow";
import {
  requestReplacement,
  type ChosenEntries,
  type Proposal,
  type ProposedEntry,
  type Replacement,
} from "./api";
import { messages } from "@/features/lists/messages";

interface ProposalReviewProps {
  proposal: Proposal;
  /** Use what the user kept, once they said yes to what it changes. */
  onUse: (chosen: ChosenEntries) => void;
  /** What the button says that puts the suggestion aside. */
  keepLabel: string;
  onKeep: () => void;
  /** Why using it did not work. */
  problem: string | null;
}

function reviewed(
  list: ListName,
  entries: ProposedEntry[],
  isPutBack = false,
): ReviewedEntry[] {
  return entries.map((proposed) => ({
    id: `${list} ${nameKey(proposed.first_name)}`,
    proposed,
    name: proposed.name,
    description: proposed.description,
    keep: true,
    isPutBack,
    refused: {},
  }));
}

/**
 * The lists that the Curator suggests, one at a time. Nothing changes until the
 * user uses them: before that, they keep or leave out each entry, change its name
 * and what belongs in it, and put back the starter entries that it left out.
 */
export default function ProposalReview({
  proposal,
  onUse,
  keepLabel,
  onKeep,
  problem,
}: ProposalReviewProps) {
  const words = useMessages(messages);
  const { review } = words;
  const langOf = useLangOf();
  const [list, setList] = useState<ListName>("styles");
  const [rows, setRows] = useState(() =>
    byList((name) => reviewed(name, proposal[name])),
  );
  const [putBack, setPutBack] = useState<ListName[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [asked, setAsked] = useState<{
    replacement: Replacement;
    chosen: ChosenEntries;
  } | null>(null);
  const [notCompared, setNotCompared] = useState(false);
  // Counts how often an entry was not right, to go to the first field of it.
  const [stops, setStops] = useState(0);
  const sectionRef = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    if (stops > 0) {
      sectionRef.current
        ?.querySelector<HTMLElement>("[aria-invalid='true']")
        ?.focus();
    }
  }, [stops]);
  // Only the answer to the latest question counts.
  const askedRef = useRef(0);

  const kept = (name: ListName) => rows[name].filter(({ keep }) => keep);
  const chosen: ChosenEntries = {
    ...byList((name) =>
      kept(name).map((entry) => ({
        name: tidyName(entry.name) || entry.proposed.name,
        description: entry.description,
      })),
    ),
    language: proposal.language,
  };
  const sizes = byList((name) => kept(name).length);
  const change = (id: string, changed: Partial<ReviewedEntry>) =>
    setRows((latest) => ({
      ...latest,
      [list]: latest[list].map((entry) =>
        entry.id === id ? { ...entry, ...changed } : entry,
      ),
    }));

  const leftOut = proposal.left_out[list].map(({ name }) => name);
  const marked = (names: string) => (
    <span lang={langOf(proposal.language)}>{names}</span>
  );
  const back = putBack.includes(list);
  const ask = () => {
    setNotCompared(false);
    const asking = ++askedRef.current;
    requestReplacement(chosen).then(
      (replacement) => {
        if (asking === askedRef.current) {
          setAsked({ replacement, chosen });
        }
      },
      (error: unknown) => {
        if (asking !== askedRef.current) {
          return;
        }
        const wrong = refusedRows(refusals(error), rows);
        if (!wrong) {
          setNotCompared(true);
          return;
        }
        setRows((latest) => markedRows(latest, wrong.refused));
        setList(wrong.first.list);
        setEditing(wrong.first.id);
        setStops((count) => count + 1);
      },
    );
  };

  return (
    <section
      ref={sectionRef}
      className="proposal"
      aria-labelledby="proposal-review"
    >
      <h2 id="proposal-review">{review.title}</h2>
      <p className="proposal-soft">
        {review.about({
          sizes,
          seen: proposal.folders_seen,
          folders: proposal.folders,
        })}
      </p>
      <ListTabs
        label={review.lists}
        shown={list}
        onShow={(name) => {
          setList(name);
          setEditing(null);
          // What it would change was asked for the entries as they were.
          askedRef.current += 1;
          setAsked(null);
        }}
      />
      {rows[list].length ? (
        <ul className="proposal-rows" aria-label={review.entries}>
          {rows[list].map((entry) => (
            <ProposalRow
              key={entry.id}
              entry={entry}
              language={proposal.language}
              editing={editing === entry.id}
              onChange={(changed) => change(entry.id, changed)}
              onEdit={(open) => setEditing(open ? entry.id : null)}
            />
          ))}
        </ul>
      ) : (
        <p className="list-empty">{review.empty[list]}</p>
      )}
      <p className="proposal-left">
        <span>
          {back
            ? review.arePutBack(leftOut, marked)
            : leftOut.length
              ? review.leftOut(leftOut, marked)
              : review.keepsAll[list]}
        </span>
        {leftOut.length > 0 && !back && (
          <button
            type="button"
            className="text-link"
            onClick={() => {
              setPutBack((latest) => [...latest, list]);
              setRows((latest) => ({
                ...latest,
                [list]: [
                  ...latest[list],
                  ...reviewed(list, proposal.left_out[list], true),
                ],
              }));
            }}
          >
            {review.putBack}
          </button>
        )}
      </p>
      <div className="proposal-actions">
        <button type="button" className="button button-filled" onClick={ask}>
          {review.use}
        </button>
        <button type="button" className="button" onClick={onKeep}>
          {keepLabel}
        </button>
      </div>
      <p className="proposal-soft proposal-foot">{review.foot}</p>
      {asked && (
        <ListQuestion
          question={words.questions.replace(asked.replacement)}
          onConfirm={() => {
            setAsked(null);
            onUse(asked.chosen);
          }}
          onCancel={() => setAsked(null)}
        />
      )}
      {(notCompared || problem) && (
        <p className="lists-problem" role="alert">
          {notCompared ? review.notCompared : problem}
        </p>
      )}
    </section>
  );
}
