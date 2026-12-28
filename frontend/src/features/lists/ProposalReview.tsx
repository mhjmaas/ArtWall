import { useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { nameKey, tidyName } from "@/lib/searchText";
import { byList, LIST_NAMES, type ListName } from "./api";
import ListQuestion from "./ListQuestion";
import ProposalRow, { type ReviewedEntry } from "./ProposalRow";
import {
  requestReplacement,
  type ChosenEntry,
  type Proposal,
  type ProposedEntry,
  type Replacement,
} from "./proposalApi";
import { messages } from "./messages";

type Chosen = Record<ListName, ChosenEntry[]>;

interface ProposalReviewProps {
  proposal: Proposal;
  /** Use what the user kept, once they said yes to what it changes. */
  onUse: (chosen: Chosen) => void;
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
    id: `${list} ${nameKey(proposed.name)}`,
    proposed,
    name: proposed.name,
    description: proposed.description,
    keep: true,
    isPutBack,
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
  const [list, setList] = useState<ListName>("styles");
  const [rows, setRows] = useState(() =>
    byList((name) => reviewed(name, proposal[name])),
  );
  const [putBack, setPutBack] = useState<ListName[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [asked, setAsked] = useState<{
    replacement: Replacement;
    chosen: Chosen;
  } | null>(null);
  const [notCompared, setNotCompared] = useState(false);
  // Only the answer to the latest question counts.
  const askedRef = useRef(0);

  const kept = (name: ListName) => rows[name].filter(({ keep }) => keep);
  const chosen: Chosen = byList((name) =>
    kept(name).map((entry) => ({
      name: tidyName(entry.name) || entry.proposed.name,
      description: entry.description,
    })),
  );
  const sizes = byList((name) => kept(name).length);
  const change = (id: string, changed: Partial<ReviewedEntry>) =>
    setRows((latest) => ({
      ...latest,
      [list]: latest[list].map((entry) =>
        entry.id === id ? { ...entry, ...changed } : entry,
      ),
    }));

  const leftOut = proposal.left_out[list].map(({ name }) => name);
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
      () => {
        if (asking === askedRef.current) {
          setNotCompared(true);
        }
      },
    );
  };

  return (
    <section className="proposal" aria-labelledby="proposal-review">
      <h2 id="proposal-review">{review.title}</h2>
      <p className="proposal-soft">
        {review.about({
          sizes,
          seen: proposal.folders_seen,
          folders: proposal.folders,
        })}
      </p>
      <div className="lists-tabs" role="group" aria-label={review.lists}>
        {LIST_NAMES.map((name) => (
          <button
            key={name}
            type="button"
            aria-pressed={name === list}
            onClick={() => {
              setList(name);
              setEditing(null);
              // What it would change was asked for the entries as they were.
              askedRef.current += 1;
              setAsked(null);
            }}
          >
            {words.names[name]}
          </button>
        ))}
      </div>
      {rows[list].length ? (
        <ul className="proposal-rows" aria-label={review.entries}>
          {rows[list].map((entry) => (
            <ProposalRow
              key={entry.id}
              entry={entry}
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
            ? review.arePutBack(leftOut)
            : leftOut.length
              ? review.leftOut(leftOut)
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
