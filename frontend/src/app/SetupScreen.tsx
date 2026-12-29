import FileNamesRow from "@/features/file-names/FileNamesRow";
import FoldersPanel from "@/features/folders/FoldersPanel";
import { messages as folderMessages } from "@/features/folders/messages";
import { useFolders } from "@/features/folders/useFolders";
import CurateMore from "@/features/curator/CurateMore";
import ModelPanel from "@/features/curator/ModelPanel";
import { messages as curatorMessages } from "@/features/curator/language/messages";
import { useCuratorModel } from "@/features/curator/useCuratorModel";
import LogPanel from "@/features/curator/LogPanel";
import { useCuratorLog } from "@/features/curator/useCuratorLog";
import LanguageNote from "@/features/language/LanguageNote";
import LanguagePanel from "@/features/language/LanguagePanel";
import { messages as languageMessages } from "@/features/language/messages";
import ListsPanel from "@/features/lists/ListsPanel";
import { messages as listMessages } from "@/features/lists/messages";
import { useProposing } from "@/features/lists/proposing/useProposing";
import SourcesOverview from "@/features/lookup/sources/SourcesOverview";
import { sourcesLevel } from "@/features/lookup/sources/sourcesLevel";
import {
  useSources,
  type SourcesState,
} from "@/features/lookup/sources/hooks/useSources";
import {
  messages as sourceMessages,
  type SourceWords,
} from "@/features/lookup/sources/messages";
import { messages as webMessages } from "@/features/lookup/web/messages";
import SetupPage from "@/features/setup/SetupPage";
import StartOverPanel from "@/features/starting-over/StartOverPanel";
import { messages as startOverMessages } from "@/features/starting-over/messages";
import FramesPanel from "@/features/frames/FramesPanel";
import {
  messages as frameMessages,
  type FrameWords,
} from "@/features/frames/messages";
import TranslationsBox from "@/features/translating/TranslationsBox";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import {
  SOURCES_PART,
  type SetupPlace,
  type SetupWays,
} from "@/lib/navigation/setupPlace";

/** The part of Settings that shows the Curator's model. */
export const MODEL_PART = "model";

/** The part of Settings with the language of Artwall. */
const LANGUAGE_PART = "language";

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
  /** Opens the Curator's page in place of this one. Null while something waits behind
   * this page. */
  onOpenCurator: (() => void) | null;
  /** Artwall is empty now, so nothing that this page has loaded holds any more. */
  onStartedOver: () => void;
  onClose: () => void;
}

/** The Frames in a few words, with the favorite first. */
function framesNote(
  { household, frames, favorite }: Frames,
  { part }: FrameWords,
  { frame }: SharedMessages,
): string {
  if (!household) {
    return "";
  }
  if (!favorite) {
    return part.notConnected;
  }
  if (frames.length > 1) {
    return part.several(favorite.name, frames.length - 1);
  }
  return favorite.state === "silent" ? frame.state.silent : favorite.name;
}

/** The metadata sources in a few words. */
function sourcesNote(
  { list, web: { web } }: SourcesState,
  { part }: SourceWords,
): string {
  if (!list) {
    return part.note;
  }
  const count = list.filter(({ enabled }) => enabled).length;
  return part.inUse(count, web?.enabled ?? false);
}

/** Settings, with the parts of the features that have something to set up. */
export default function SetupScreen({
  place,
  ways,
  arrived,
  frames,
  back,
  onOpenCurator,
  onStartedOver,
  onClose,
}: SetupScreenProps) {
  const shared = useMessages(sharedMessages);
  const frameWords = useMessages(frameMessages);
  const curatorWords = useMessages(curatorMessages);
  const folderWords = useMessages(folderMessages);
  const startOverWords = useMessages(startOverMessages);
  const languageWords = useMessages(languageMessages);
  const listWords = useMessages(listMessages);
  const sourceWords = useMessages(sourceMessages);
  const webWords = useMessages(webMessages);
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
          ...folderWords.part,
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
          ...listWords.part,
          content: (
            <ListsPanel
              canAsk={model?.connected ?? false}
              proposing={proposing}
            />
          ),
        },
        {
          id: SOURCES_PART,
          name: sourceWords.part.name,
          note: sourcesNote(sources, sourceWords),
          title: sourceWords.part.title,
          hint: sourceWords.part.hint,
          content: (
            <SourcesOverview
              state={sources}
              onOpen={(level) => ways.deeper({ part: SOURCES_PART, level })}
            />
          ),
          level: sourcesLevel(sources, source, sourceWords, webWords),
          told: sources.told,
        },
        {
          id: FRAMES_PART,
          name: frameWords.part.name,
          note: framesNote(frames, frameWords, shared),
          ...(frames.frames.length > 0
            ? frameWords.part.all
            : frameWords.part.first),
          content: <FramesPanel frames={frames} />,
        },
        {
          id: MODEL_PART,
          name: curatorWords.model.name,
          note: model
            ? model.connected
              ? model.model
              : curatorWords.model.notConnected
            : "",
          title: curatorWords.model.title,
          hint: curatorWords.model.hint,
          content: (
            <ModelPanel
              state={curatorModel}
              rest={
                model?.connected && (
                  <TranslationsBox
                    only="the-rest"
                    onConnect={null}
                    onOpenCurator={onOpenCurator}
                  />
                )
              }
            />
          ),
        },
        {
          id: "log",
          name: curatorWords.log.name,
          note: log ? (log.on ? curatorWords.log.on : curatorWords.log.off) : "",
          title: curatorWords.log.title,
          hint: curatorWords.log.hint,
          content: <LogPanel state={curatorLog} />,
        },
        {
          id: LANGUAGE_PART,
          ...languageWords.part,
          note: <LanguageNote />,
          content: (
            <>
              <LanguagePanel />
              <TranslationsBox
                onConnect={
                  model && !model.connected
                    ? () => ways.instead({ part: MODEL_PART, level: null })
                    : null
                }
                onOpenCurator={onOpenCurator}
              />
            </>
          ),
        },
        {
          id: "start-over",
          ...startOverWords.part,
          content: <StartOverPanel onDone={onStartedOver} />,
        },
      ]}
      back={back}
      onClose={onClose}
    />
  );
}
