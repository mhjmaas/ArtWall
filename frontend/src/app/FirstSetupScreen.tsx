import { useState, type ReactNode } from "react";
import { reasonOf } from "@/lib/api";
import PassingFrames from "@/components/PassingFrames";
import Logo from "@/components/Logo";
import { askQueue } from "@/features/curator/queueApi";
import ModelPanel from "@/features/curator/ModelPanel";
import { useCuratorModel } from "@/features/curator/useCuratorModel";
import ListsPanel, { type ProposalWords } from "@/features/lists/ListsPanel";
import { useProposing } from "@/features/lists/useProposing";
import FrameStep from "@/features/frames/FrameStep";
import type { Frames } from "@/hooks/useFrames";
import FirstSetupPage from "@/features/first-setup/FirstSetupPage";
import SourcesStep from "@/features/lookup/sources/SourcesStep";
import ScanProgress from "@/features/first-setup/ScanProgress";
import StepPanel from "@/features/first-setup/StepPanel";
import type { Step } from "@/features/first-setup/api";
import { stepWords } from "@/features/first-setup/stepWords";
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
}

/** Where a step leads: back, past it, or on. */
interface Ways {
  back?: Step;
  skip?: Step;
  next?: Step;
}

const NUMBERS: Record<Exclude<Step, "tried">, number> = {
  folders: 1,
  frame: 2,
  model: 3,
  sources: 4,
  lists: 5,
  ready: 6,
};

const FIRST_WORDS: ProposalWords = {
  offer: "Let the Curator suggest lists",
  stop: "Stop, and use the starter lists",
  keep: "Use the starter lists",
};

/** The first-time setup, one step at a time, with the panels of Settings. */
export default function FirstSetupScreen({
  setup,
  frames,
  onLater,
  onCurating,
}: FirstSetupScreenProps) {
  const scan = useFirstScan();
  const scanning = scan?.running ?? false;
  const curatorModel = useCuratorModel();
  const proposing = useProposing();
  const [startProblem, setStartProblem] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  // The Frame was opened while the first scan went on, so the model after it leads
  // back to that.
  const [meanwhile, setMeanwhile] = useState(false);
  const { progress, goTo } = setup;
  const step = progress?.step ?? "folders";
  const from = useStepSide(progress && step);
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
    setStarting(true);
    void askQueue("start").then(
      () => finishing(onCurating),
      (reason: unknown) => {
        setStarting(false);
        setStartProblem(reasonOf(reason));
      },
    );
  };

  if (!progress) {
    // Until it is known which step the user was at.
    return (
      <div className="wall-surface first-setup">
        <Logo place="corner" />
        {setup.problem && <p role="alert">{setup.problem}</p>}
      </div>
    );
  }
  if (step === "tried") {
    return (
      <FirstSetupTried
        ids={progress.tried}
        from={from}
        busy={starting}
        problem={startProblem ?? setup.problem}
        onContinue={startCurating}
        onChange={() => goTo("folders")}
      />
    );
  }
  let panel: ReactNode = null;
  let ways: Ways = {};
  switch (step) {
    case "folders":
      if (scanning && scan) {
        panel = (
          <ScanProgress
            found={scan.found}
            onFrame={() => {
              setMeanwhile(true);
              goTo("frame");
            }}
          />
        );
      } else if (scan) {
        panel = <FirstSetupFolders />;
        ways = { next: "frame" };
      }
      break;
    case "frame":
      panel = (
        <StepPanel
          title="Your Frame"
          hint="A Samsung The Frame from 2020 or later, on the same network as Artwall."
        >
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
          title="The Curator’s model"
          hint="On a computer of your own or an online service. It has to work with the OpenAI format."
        >
          <ModelPanel state={curatorModel} />
        </StepPanel>
      );
      ways = { back: "frame", [model ? "next" : "skip"]: on };
      break;
    }
    case "sources":
      panel = (
        <StepPanel
          title="Sources to search"
          hint="Searched from top to bottom. You can add others later."
        >
          <SourcesStep hasCurator={model !== null} />
        </StepPanel>
      );
      ways = { back: "model", next: "lists" };
      break;
    case "lists":
      panel = (
        // The Curator's suggestion has a heading of its own.
        <StepPanel title={deciding ? undefined : "What your art is sorted into"}>
          <ListsPanel
            canAsk={model !== null}
            proposing={proposing}
            words={FIRST_WORDS}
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
          onWall={() => finishing(onLater)}
          busy={starting || setup.busy}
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
      number={NUMBERS[step]}
      words={stepWords(step, {
        hasFrame: frames.favorite !== null,
        model,
        scanning,
        pictures: scan?.count ?? null,
      })}
      onBack={back && (() => leave(back))}
      onSkip={skip && (() => leave(skip))}
      onNext={next && (() => leave(next))}
      onLater={onLater}
      problem={startProblem ?? setup.problem}
    >
      {panel}
    </FirstSetupPage>
  );
}
