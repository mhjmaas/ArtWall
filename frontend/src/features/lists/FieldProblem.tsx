interface FieldProblemProps {
  /** Ties it to its field. */
  id: string;
  problem: string | undefined;
}

/** What is wrong with a field, right under it. It is announced, because the field is
 * saved by leaving it, and the focus may be somewhere else by then. */
export default function FieldProblem({ id, problem }: FieldProblemProps) {
  return problem ? (
    <p id={id} className="edit-problem" role="alert">
      {problem}
    </p>
  ) : null;
}

/** What makes a field belong to its problem. */
export const withProblem = (id: string, problem: string | undefined) => ({
  "aria-invalid": problem !== undefined,
  "aria-describedby": problem === undefined ? undefined : id,
});
