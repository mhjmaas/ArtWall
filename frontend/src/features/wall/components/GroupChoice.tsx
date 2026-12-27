import { messages } from "@/features/wall/messages";
import { useMessages } from "@/hooks/useMessages";
import { GROUPINGS, type Grouping } from "@/lib/wallGroups";

export interface GroupingChoice {
  chosen: Grouping;
  /** The filters make the groups now, whatever was chosen. */
  byFilters: boolean;
  choose: (group: Grouping) => void;
}

/** Choose what the sections of the wall are. */
export default function GroupChoice({ grouping }: { grouping: GroupingChoice }) {
  const { title, names, byFilters } = useMessages(messages).groups;
  return (
    <section className="menu-section">
      <h2>{title}</h2>
      <div
        className="segments segments-in-rows"
        role="radiogroup"
        aria-label={title}
      >
        {GROUPINGS.map((group) => (
          <label key={group}>
            <input
              type="radio"
              name="group"
              checked={grouping.chosen === group}
              onChange={() => grouping.choose(group)}
            />
            {names[group]}
          </label>
        ))}
      </div>
      {grouping.byFilters && (
        <p className="menu-remark">{byFilters}</p>
      )}
    </section>
  );
}
