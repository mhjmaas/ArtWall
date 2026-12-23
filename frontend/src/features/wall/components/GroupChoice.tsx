import { GROUPINGS, type Grouping } from "@/lib/wallGroups";

export interface GroupingChoice {
  chosen: Grouping;
  /** The filters make the groups now, whatever was chosen. */
  byFilters: boolean;
  choose: (group: Grouping) => void;
}

/** Choose what the sections of the wall are. */
export default function GroupChoice({ grouping }: { grouping: GroupingChoice }) {
  return (
    <section className="menu-section">
      <h2>Group the wall by</h2>
      <div
        className="segments segments-in-rows"
        role="radiogroup"
        aria-label="Group the wall by"
      >
        {GROUPINGS.map(({ group, name }) => (
          <label key={group}>
            <input
              type="radio"
              name="group"
              checked={grouping.chosen === group}
              onChange={() => grouping.choose(group)}
            />
            {name}
          </label>
        ))}
      </div>
      {grouping.byFilters && (
        <p className="menu-remark">Your filters make the groups now.</p>
      )}
    </section>
  );
}
