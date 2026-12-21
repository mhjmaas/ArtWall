import { useRef, useState } from "react";
import { nameKey, tidyName } from "@/lib/searchText";
import { byList, LIST_NAMES, type ListName } from "./api";
import ListQuestion from "./ListQuestion";
import ProposalRow, { type ReviewedEntry } from "./ProposalRow";
import {
  requestReplacement,
  type ChosenEntry,
  type Proposal,
  type ProposedEntry,
} from "./proposalApi";
import { listSizes, LIST_WORDS, replaceQuestion, type Question } from "./wording";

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

const PUT_BACK = "Put back from the starter lists";

function reviewed(list: ListName, entries: ProposedEntry[]): ReviewedEntry[] {
  return entries.map((proposed) => ({
    id: `${list} ${nameKey(proposed.name)}`,
    proposed,
    name: proposed.name,
    description: proposed.description,
    keep: true,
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
  const [list, setList] = useState<ListName>("styles");
  const [rows, setRows] = useState(() =>
    byList((name) => reviewed(name, proposal[name])),
  );
  const [putBack, setPutBack] = useState<ListName[]>([]);
  const [editing, setEditing] = useState<string | null>(null);
  const [asked, setAsked] = useState<{ question: Question; chosen: Chosen } | null>(
    null,
  );
  const [askProblem, setAskProblem] = useState<string | null>(null);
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
    setAskProblem(null);
    const asking = ++askedRef.current;
    requestReplacement(chosen).then(
      (replacement) => {
        if (asking === askedRef.current) {
          setAsked({ question: replaceQuestion(replacement), chosen });
        }
      },
      () => {
        if (asking === askedRef.current) {
          setAskProblem("What the lists would become could not be worked out.");
        }
      },
    );
  };

  return (
    <section className="proposal" aria-labelledby="proposal-review">
      <h2 id="proposal-review">The Curator’s suggestion</h2>
      <p className="proposal-soft">
        {listSizes(sizes)}, from {proposal.folders_seen} of your {proposal.folders}{" "}
        folders. Remove what you do not want.
      </p>
      <div className="lists-tabs" role="group" aria-label="Suggested lists">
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
            {LIST_WORDS[name].name}
          </button>
        ))}
      </div>
      {rows[list].length ? (
        <ul className="proposal-rows" aria-label="Suggested entries">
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
        <p className="list-empty">
          It suggests no {LIST_WORDS[list].name.toLowerCase()}.
        </p>
      )}
      <p className="proposal-left">
        <span>
          {back
            ? `Put back: ${leftOut.join(", ")}.`
            : leftOut.length
              ? `Left out from the starter lists: ${leftOut.join(", ")}.`
              : list === "collections"
                ? "Collections never come from the starter lists."
                : `It keeps every starter ${LIST_WORDS[list].one}.`}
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
                  ...reviewed(
                    list,
                    proposal.left_out[list].map((entry) => ({
                      ...entry,
                      reason: PUT_BACK,
                    })),
                  ),
                ],
              }));
            }}
          >
            Put them back
          </button>
        )}
      </p>
      <div className="proposal-actions">
        <button type="button" className="button button-filled" onClick={ask}>
          Use these lists
        </button>
        <button type="button" className="button" onClick={onKeep}>
          {keepLabel}
        </button>
      </div>
      <p className="proposal-soft proposal-foot">
        Entries that your works have, and those that you made or changed, stay. You
        can change everything later.
      </p>
      {asked && (
        <ListQuestion
          question={asked.question}
          onConfirm={() => {
            setAsked(null);
            onUse(asked.chosen);
          }}
          onCancel={() => setAsked(null)}
        />
      )}
      {(askProblem ?? problem) && (
        <p className="lists-problem" role="alert">
          {askProblem ?? problem}
        </p>
      )}
    </section>
  );
}
