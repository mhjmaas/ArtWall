import FileNamesRow from "@/features/file-names/FileNamesRow";
import FoldersPanel from "@/features/folders/FoldersPanel";
import { useFolders } from "@/features/folders/useFolders";
import CurateMore from "@/features/curator/CurateMore";
import ModelPanel from "@/features/curator/ModelPanel";
import { useCuratorModel } from "@/features/curator/useCuratorModel";
import LogPanel from "@/features/curator/LogPanel";
import { useCuratorLog } from "@/features/curator/useCuratorLog";
import ListsPanel from "@/features/lists/ListsPanel";
import { useProposing } from "@/features/lists/useProposing";
import {
  useSourcesInUse,
  type SourcesInUse,
} from "@/features/lookup/sources/hooks/useSourcesInUse";
import SetupPage from "@/features/setup/SetupPage";
import StartOverPanel from "@/features/starting-over/StartOverPanel";
import FramesPanel from "@/features/frames/FramesPanel";
import type { Frames } from "@/hooks/useFrames";

/** The part of Settings that shows the Curator's model. */
export const MODEL_PANEL = "model";

/** The part of Settings with the Frames. */
export const FRAMES_PANEL = "frames";

interface SetupScreenProps {
  /** The part that shows at the start; without it, the folders. */
  startPanel?: string;
  frames: Frames;
  /** The way back to the page that it was opened from. */
  back: { label: string; href: string };
  sourcesHref: string;
  onOpenSources: () => void;
  /** Artwall is empty now, so nothing that this page has loaded holds any more. */
  onStartedOver: () => void;
  onClose: () => void;
}

/** The Frames in a few words, with the favorite first. */
function framesNote({ household, frames, favorite }: Frames): string {
  if (!household) {
    return "";
  }
  if (!favorite) {
    return "Not connected";
  }
  if (frames.length > 1) {
    return `${favorite.name} and ${frames.length - 1} more`;
  }
  return favorite.state === "silent" ? "Does not answer" : favorite.name;
}

/** The metadata sources in a few words. */
function sourcesNote({ names, web }: SourcesInUse): string {
  const sources = names.length ? `${names.length} in use` : "None in use";
  return web ? `${sources}, and web search` : sources;
}

/** Settings, with the panels of the features that have something to set up. */
export default function SetupScreen({
  startPanel,
  frames,
  back,
  sourcesHref,
  onOpenSources,
  onStartedOver,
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
      entries={[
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
              <FileNamesRow />
            </>
          ),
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
          name: "Metadata sources",
          note: sourcesInUse
            ? sourcesNote(sourcesInUse)
            : "Where details are looked up",
          href: sourcesHref,
          onOpen: onOpenSources,
        },
        {
          id: FRAMES_PANEL,
          name: "Your Frames",
          note: framesNote(frames),
          ...(frames.frames.length > 0
            ? {
                title: "Your Frames",
                hint: "Your art goes straight to these TVs, over your own network.",
              }
            : {
                title: "Your Frame",
                hint: "A Samsung The Frame from 2020 or later, on the same network as Artwall.",
              }),
          content: <FramesPanel frames={frames} />,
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
          id: "log",
          name: "Curator’s log",
          note: log ? (log.on ? "On, the last 50 tasks" : "Off") : "",
          title: "Curator’s log",
          hint: "Everything the Curator and its model said and did, step by step. It stays on this computer.",
          content: <LogPanel state={curatorLog} />,
        },
        {
          id: "start-over",
          name: "Start over",
          note: "With an empty catalog",
          title: "Start over",
          hint: "Artwall forgets what it knows about your art, looks through it again, and opens the first-time setup.",
          content: <StartOverPanel onDone={onStartedOver} />,
        },
      ]}
      back={back}
      onClose={onClose}
    />
  );
}
