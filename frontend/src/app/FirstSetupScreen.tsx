import { useState, type ReactNode } from "react";
import { asError, reasonOf } from "@/lib/requestErrors";
import PassingFrames from "@/components/PassingFrames";
import Logo from "@/components/Logo";
import { askQueue } from "@/features/curator/queueApi";
import ModelPanel from "@/features/curator/ModelPanel";
import {
  useFilePicker,
  type StartAdding,
} from "@/features/adding/useFilePicker";
import { messages as curatorMessages } from "@/features/curator/language/messages";
import { useCuratorModel } from "@/features/curator/useCuratorModel";
import ListsPanel from "@/features/lists/ListsPanel";
import { messages as listMessages } from "@/features/lists/messages";
import { useProposing } from "@/features/lists/proposing/useProposing";
import FrameStep from "@/features/frames/FrameStep";
import { messages as frameMessages } from "@/features/frames/messages";
import LanguagePanel from "@/features/language/LanguagePanel";
import { messages as languageMessages } from "@/features/language/messages";
import { useStartingLanguage } from "@/features/language/useStartingLanguage";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import FirstSetupPage from "@/features/first-setup/FirstSetupPage";
import SourcesStep from "@/features/lookup/sources/SourcesStep";
import ScanProgress from "@/features/first-setup/ScanProgress";
import FirstPicture from "@/features/first-setup/FirstPicture";
import StepPanel from "@/features/first-setup/StepPanel";
import type { Step } from "@/features/first-setup/api";
import { messages } from "@/features/first-setup/messages";
import { placeOfStep } from "@/features/first-setup/stepOrder";
import { stepWords } from "@/features/first-setup/stepWords";
import { useArtFound } from "@/features/first-setup/useArtFound";
import { useFirstScan } from "@/features/first-setup/useFirstScan";
import { useStepSide } from "@/features/first-setup/useStepSide";
import type { FirstSetup } from "@/features/first-setup/useFirstSetup";
import FirstSetupFolders from "./FirstSetupFolders";
import FirstSetupReady from "./FirstSetupReady";
import FirstSetupTried from "./FirstSetupTried";

interface FirstSetupScreenProps {
  setup: FirstSetup;
  frames: Frames;
  onLater: () => void;
  /** Leave for the Curator's page, once it has started. */
  onCurating: () => void;
  /** Add a picture from the folders, and come back to it. */
  addInStep: StartAdding;
  /** Finish the setup, and add a picture as from the wall. */
  addAtEnd: StartAdding;
}

/** Where a step leads: back, past it, or on. */
interface Ways {
  back?: Step;
  skip?: Step;
  next?: Step;
}

/** The first-time setup, one step at a time, with the panels of Settings. */
export default function FirstSetupScreen({
  setup,
  frames,
  onLater,
  onCurating,
  addInStep,
  addAtEnd,
}: FirstSetupScreenProps) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages);
  const frameWords = useMessages(frameMessages);
  const listWords = useMessages(listMessages);
  const curatorWords = useMessages(curatorMessages);
  const languageWords = useMessages(languageMessages);
  const scan = useFirstScan();
  const found = useArtFound(scan);
  const scanning = found?.is === "scanning";
  const snapshot = scan?.snapshot ?? null;
  const curatorModel = useCuratorModel();
  const proposing = useProposing();
  const [startProblem, setStartProblem] = useState<Error | null>(null);
  const [isLeaving, setIsLeaving] = useState(false);
  // The Frame was opened while the first scan went on, so the model after it leads
  // back to that.
  const [meanwhile, setMeanwhile] = useState(false);
  const { progress, goTo } = setup;
  const step = progress?.step ?? "folders";
  const asksLanguage = progress?.asks_language ?? false;
  const starting = useStartingLanguage(
    progress !== null && step === "language",
    progress?.step === "language" && !setup.busy && !setup.problem,
  );
  const from = useStepSide(progress && step);
  // Here, so that a choice of a file stays open when copied art changes the step.
  const picker = useFilePicker(step === "ready" ? addAtEnd : addInStep);
  const leave = (to: Step) => {
    if (to !== "model" && to !== "frame") {
      setMeanwhile(false);
    }
    goTo(to);
  };
  const model = curatorModel.model?.connected ? curatorModel.model.model : null;
  // The Curator suggests lists, or its suggestion waits for the user.
  const deciding = Boolean(
    proposing.status?.running || proposing.waiting?.proposal,
  );

  /** Keep that the setup is finished, and then leave. */
  const finishing = (leave: () => void) =>
    void setup.finish().then((finished) => finished && leave());
  /** Start the first run, and leave for the Curator's page. */
  const startCurating = () => {
    setIsLeaving(true);
    void askQueue("start").then(
      () => finishing(onCurating),
      (reason: unknown) => {
        setIsLeaving(false);
        setStartProblem(asError(reason));
      },
    );
  };

  const failed = startProblem ?? setup.problem;
  const problem = failed ? reasonOf(failed, shared) : starting.problem;
  const needsArt = step === "folders" || step === "ready";
  const waits =
    (needsArt && !found) || (step === "language" && !starting.isKnown && !failed);
  if (!progress || waits) {
    // Until it is known which step the user was at, and what that says.
    return (
      <div className="wall-surface first-setup">
        <Logo place="corner" />
        {problem && <p role="alert">{progress ? problem : words.notLoaded(problem)}</p>}
      </div>
    );
  }
  if (step === "tried") {
    return (
      <FirstSetupTried
        ids={progress.tried}
        from={from}
        busy={isLeaving}
        problem={problem}
        onContinue={startCurating}
        onChange={() => goTo("folders")}
      />
    );
  }
  let panel: ReactNode = null;
  let ways: Ways = {};
  switch (step) {
    case "language":
      panel = (
        <StepPanel
          title={languageWords.part.title}
          hint={languageWords.part.hint}
        >
          <LanguagePanel onChosen={starting.onChosen} />
        </StepPanel>
      );
      ways = { next: "folders" };
      break;
    case "folders":
      if (found?.is === "scanning" && scan) {
        panel = (
          <ScanProgress
            found={scan.found}
            onFrame={() => {
              setMeanwhile(true);
              goTo("frame");
            }}
          />
        );
      } else if (found?.is === "nothing") {
        panel = <FirstPicture onAdd={picker.open} />;
        ways = { skip: "frame" };
      } else if (found) {
        panel = (
          <FirstSetupFolders
            snapshot={snapshot}
            onAddAnother={found.is === "first-picture" ? picker.open : null}
          />
        );
        ways = { next: "frame" };
      }
      if (asksLanguage) {
        ways.back = "language";
      }
      break;
    case "frame":
      panel = (
        <StepPanel {...frameWords.part.first}>
          <FrameStep frames={frames} />
        </StepPanel>
      );
      ways = {
        back: "folders",
        [frames.favorite ? "next" : "skip"]: "model",
      };
      break;
    case "model": {
      // What comes after it needs the folders, which wait for the scan.
      const on = scanning || meanwhile ? "folders" : "sources";
      panel = (
        <StepPanel
          title={curatorWords.model.title}
          hint={curatorWords.model.hint}
        >
          <ModelPanel state={curatorModel} />
        </StepPanel>
      );
      ways = { back: "frame", [model ? "next" : "skip"]: on };
      break;
    }
    case "sources":
      panel = (
        <StepPanel {...words.sources}>
          <SourcesStep hasCurator={model !== null} />
        </StepPanel>
      );
      ways = { back: "model", next: "lists" };
      break;
    case "lists":
      panel = (
        // The Curator's suggestion has a heading of its own.
        <StepPanel title={deciding ? undefined : listWords.part.title}>
          <ListsPanel
            canAsk={model !== null}
            proposing={proposing}
            proposalWords={words.proposal}
            onUsed={() => goTo("ready")}
          />
        </StepPanel>
      );
      // Curating needs the lists, so they are settled before it goes on.
      ways = deciding ? { back: "sources" } : { back: "sources", next: "ready" };
      break;
    case "ready":
      panel = (
        <FirstSetupReady
          frame={frames.favorite?.name ?? null}
          model={model}
          onChange={goTo}
          snapshot={snapshot}
          onAdd={found?.is === "nothing" ? picker.open : null}
          onWall={() => finishing(onLater)}
          busy={isLeaving || setup.busy}
          onStart={startCurating}
          onTry={setup.tryFew}
        />
      );
      ways = { back: "lists" };
      break;
  }
  const { back, skip, next } = ways;

  return (
    <FirstSetupPage
      shown={step}
      from={from}
      behind={step === "folders" && scanning && <PassingFrames />}
      place={placeOfStep(step, asksLanguage)}
      words={stepWords(
        step,
        {
          followsHomeAssistant: starting.followsHomeAssistant,
          hasFrame: frames.favorite !== null,
          hasModel: model !== null,
          // The other steps do not wait until it is known.
          found: found ?? { is: "art" },
          pictures: scan?.count ?? null,
        },
        words,
      )}
      onBack={back && (() => leave(back))}
      onSkip={skip && (() => leave(skip))}
      onNext={next && (() => leave(next))}
      onLater={onLater}
      problem={problem}
    >
      {panel}
      {picker.input}
    </FirstSetupPage>
  );
}
