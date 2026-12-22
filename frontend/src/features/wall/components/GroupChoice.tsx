import { GROUPINGS, type Grouping } from "@/lib/wallGroups";
import { MenuSection } from "./WallMenu";

export interface GroupingChoice {
  chosen: Grouping;
  /** The filters make the groups now, whatever was chosen. */
  byFilters: boolean;
  choose: (group: Grouping) => void;
}

/** Choose what the sections of the wall are. */
export default function GroupChoice({ grouping }: { grouping: GroupingChoice }) {
  return (
    <MenuSection title="Group the wall by">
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
    </MenuSection>
  );
}
