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
import SourcesOverview from "@/features/lookup/sources/SourcesOverview";
import { sourcesLevel } from "@/features/lookup/sources/sourcesLevel";
import {
  useSources,
  type SourcesState,
} from "@/features/lookup/sources/hooks/useSources";
import SetupPage from "@/features/setup/SetupPage";
import StartOverPanel from "@/features/starting-over/StartOverPanel";
import FramesPanel from "@/features/frames/FramesPanel";
import type { Frames } from "@/hooks/useFrames";
import {
  SOURCES_PART,
  type SetupPlace,
  type SetupWays,
} from "@/lib/navigation/setupPlace";

/** The part of Settings that shows the Curator's model. */
export const MODEL_PART = "model";

/** The part of Settings with the Frames. */
export const FRAMES_PART = "frames";

interface SetupScreenProps {
  /** The part that is open, and what is open in it. */
  place: SetupPlace;
  ways: SetupWays;
  /** The user came here, and did not load the page here. */
  arrived: boolean;
  frames: Frames;
  /** The way back to the page that it was opened from. */
  back: { label: string; href: string };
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
function sourcesNote({ list, web: { web } }: SourcesState): string {
  if (!list) {
    return "Where details are looked up";
  }
  const count = list.filter(({ enabled }) => enabled).length;
  const sources = count ? `${count} in use` : "None in use";
  return web?.enabled ? `${sources}, and web search` : sources;
}

/** Settings, with the parts of the features that have something to set up. */
export default function SetupScreen({
  place,
  ways,
  arrived,
  frames,
  back,
  onStartedOver,
  onClose,
}: SetupScreenProps) {
  const folders = useFolders();
  const atSources = place.part === SOURCES_PART;
  const source = atSources ? place.level : null;
  const sources = useSources(atSources, source, () =>
    ways.up({ part: SOURCES_PART, level: null }),
  );
  const curatorModel = useCuratorModel();
  const { model } = curatorModel;
  const curatorLog = useCuratorLog();
  const { log } = curatorLog;
  const proposing = useProposing();
  return (
    <SetupPage
      place={place}
      ways={ways}
      arrived={arrived}
      parts={[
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
          id: SOURCES_PART,
          name: "Metadata sources",
          note: sourcesNote(sources),
          title: "Where details come from",
          hint: "You and the Curator look up titles, artists and years here.",
          content: (
            <SourcesOverview
              state={sources}
              onOpen={(level) => ways.deeper({ part: SOURCES_PART, level })}
            />
          ),
          level: sourcesLevel(sources, source),
          told: sources.told,
        },
        {
          id: FRAMES_PART,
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
          id: MODEL_PART,
          name: "Curator’s model",
          note: model ? (model.connected ? model.model : "Not connected") : "",
          title: "The Curator’s model",
          hint: "On a computer of your own or an online service. It has to work with the OpenAI format.",
          content: <ModelPanel state={curatorModel} />,
        },
        {
          id: "log",
          name: "Curator’s log",
          note: log ? (log.on ? "On, the last 100 tasks" : "Off") : "",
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
