import MenuLink from "@/components/MenuLink";
import type { CurateScope } from "@/features/curator/CurateAgainPanel";
import CuratorMenuRow from "@/features/curator/CuratorMenuRow";
import type { CuratorModel } from "@/features/curator/api";
import { messages as queueMessages } from "@/features/curator/language/queue/messages";
import type { Queue } from "@/features/curator/useQueue";
import { RandomMenuSection } from "@/features/random-work/RandomWork";
import type { RandomWork } from "@/features/random-work/useRandomWork";
import AppearanceChoice from "@/features/wall/components/AppearanceChoice";
import CatalogStatus from "@/features/wall/components/CatalogStatus";
import FinishSettingUp from "@/features/wall/components/FinishSettingUp";
import GroupChoice, {
  type GroupingChoice,
} from "@/features/wall/components/GroupChoice";
import WallMenu from "@/features/wall/components/WallMenu";
import type { Lights } from "@/features/wall/hooks/useLights";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import type { PageLink } from "@/lib/navigation/routing";
import type { WallState } from "@/lib/wallState";
import { messages } from "./language/messages";

interface MenuProps {
  state: WallState;
  /** The search and filters choose the works on the wall. */
  filtered: boolean;
  /** Null at the start of the wall, and where the ledge has room for the logo. */
  onHome: (() => void) | null;
  /** Null where the ledge has room for it. */
  onAddPicture: (() => void) | null;
  /** Null where the ledge has room for it. */
  random: RandomWork | null;
  grouping: GroupingChoice;
  lights: Lights;
  /** The Curator's stored model, once it has loaded. */
  model: CuratorModel | null;
  queue: Queue;
  /** The Curator's page. */
  curatorLink: PageLink;
  /** The way back to the first-time setup, until it is finished. */
  finishLink: PageLink | null;
  settingsLink: PageLink;
  onCurateAgain: (scope: CurateScope) => void;
  onRescan: () => void;
}

/** The menu at the end of the wall's ledge, from top to bottom. What comes and goes
 * is at the top, because it stands on its foot. */
export default function Menu({
  state,
  filtered,
  onHome,
  onAddPicture,
  random,
  grouping,
  lights,
  model,
  queue,
  curatorLink,
  finishLink,
  settingsLink,
  onCurateAgain,
  onRescan,
}: MenuProps) {
  const { menu } = useMessages(messages);
  const { again } = useMessages(queueMessages);
  const { addPicture } = useMessages(sharedMessages).wall;
  const { works, staleness } = state;
  return (
    <WallMenu attention={staleness && menu.outOfDate}>
      {(close) => (
        <>
          {finishLink && <FinishSettingUp link={finishLink} />}
          <div className="menu-choices">
            {onHome && (
              <button
                type="button"
                // The ledge has the logo from here on.
                className="text-link menu-home sm:hidden"
                onClick={() => {
                  close();
                  onHome();
                }}
              >
                {menu.toStart}
              </button>
            )}
            {(onAddPicture || random) && (
              <div className="flex flex-col gap-[10px]">
                {onAddPicture && (
                  <button
                    type="button"
                    className="button w-full"
                    onClick={() => {
                      close();
                      onAddPicture();
                    }}
                  >
                    {addPicture}
                  </button>
                )}
                {random && <RandomMenuSection random={random} />}
              </div>
            )}
            <GroupChoice grouping={grouping} />
            <AppearanceChoice lights={lights} />
          </div>
          <div className="menu-rows">
            <CuratorMenuRow
              link={curatorLink}
              model={model}
              queue={queue}
              curateThese={
                filtered && works > 0
                  ? {
                      label: again.these(works),
                      onOpen: () => onCurateAgain("wall"),
                    }
                  : null
              }
            />
            <CatalogStatus state={state} onRescan={onRescan} />
            <div className="menu-part">
              <MenuLink
                link={settingsLink}
                line={menu.settings}
              />
            </div>
          </div>
        </>
      )}
    </WallMenu>
  );
}
