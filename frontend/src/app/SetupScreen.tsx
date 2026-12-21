import FoldersPanel from "@/features/folders/FoldersPanel";
import { useFolders } from "@/features/folders/useFolders";
import CurateMore from "@/features/curator/CurateMore";
import ModelPanel from "@/features/curator/ModelPanel";
import { useCuratorModel } from "@/features/curator/useCuratorModel";
import LogPanel from "@/features/curator/LogPanel";
import { useCuratorLog } from "@/features/curator/useCuratorLog";
import ListsPanel from "@/features/lists/ListsPanel";
import { useProposing } from "@/features/lists/useProposing";
import { useSourcesInUse } from "@/features/lookup/useSourcesInUse";
import SetupPage from "@/features/setup/SetupPage";

/** The part of the setup that shows the Curator's model. */
export const MODEL_PANEL = "model";

interface SetupScreenProps {
  /** The part that shows at the start; without it, the folders. */
  startPanel?: string;
  wallHref: string;
  sourcesHref: string;
  onOpenSources: () => void;
  onClose: () => void;
}

/** Artwall setup, with the panels of the features that have something to set up. */
export default function SetupScreen({
  startPanel,
  wallHref,
  sourcesHref,
  onOpenSources,
  onClose,
}: SetupScreenProps) {
  const folders = useFolders();
  const sourcesInUse = useSourcesInUse();
  const curatorModel = useCuratorModel();
  const { model } = curatorModel;
  const curatorLog = useCuratorLog();
  const { log } = curatorLog;
  const proposing = useProposing();
  return (
    <SetupPage
      startId={startPanel}
      panels={[
        {
          id: "folders",
          name: "Folders",
          note: "What is art, and what is not",
          title: "What is in each folder",
          hint: "A folder follows the one around it until you mark it.",
          content: (
            <>
              <FoldersPanel marks={folders} />
              <CurateMore marked={folders.marked} />
            </>
          ),
        },
        {
          id: MODEL_PANEL,
          name: "Curator’s model",
          note: model ? (model.connected ? model.model : "Not connected") : "",
          title: "The Curator’s model",
          hint: "On a computer of your own or an online service. It has to work with the OpenAI format.",
          content: <ModelPanel state={curatorModel} />,
        },
        {
          id: "lists",
          name: "Styles, tags and collections",
          note: "What the Curator sorts into",
          title: "What your art is sorted into",
          hint: "The Curator chooses only from these lists. A sentence about what belongs in each helps it choose well.",
          content: (
            <ListsPanel
              canAsk={model?.connected ?? false}
              proposing={proposing}
            />
          ),
        },
        {
          id: "log",
          name: "Curator’s log",
          note: log ? (log.on ? "On, the last 50 tasks" : "Off") : "",
          title: "Curator’s log",
          hint: "Everything the Curator and its model said and did, step by step. It stays on this computer.",
          content: <LogPanel state={curatorLog} />,
        },
      ]}
      links={[
        {
          name: "Metadata sources",
          note: sourcesInUse
            ? sourcesInUse.length
              ? `${sourcesInUse.length} in use`
              : "None in use"
            : "Where details are looked up",
          href: sourcesHref,
          onOpen: onOpenSources,
        },
      ]}
      back={{ label: "Back to the wall", href: wallHref }}
      onClose={onClose}
    />
  );
}
