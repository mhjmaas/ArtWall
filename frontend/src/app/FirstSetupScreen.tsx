import { useState, type ReactNode } from "react";
import { reasonOf } from "@/lib/api";
import { askQueue } from "@/features/curator/queueApi";
import ModelPanel from "@/features/curator/ModelPanel";
import { useCuratorModel } from "@/features/curator/useCuratorModel";
import ListsPanel, { type ProposalWords } from "@/features/lists/ListsPanel";
import { useProposing } from "@/features/lists/useProposing";
import FirstSetupPage from "@/features/first-setup/FirstSetupPage";
import SourcesStep from "@/features/lookup/SourcesStep";
import ScanProgress from "@/features/first-setup/ScanProgress";
import StepPanel from "@/features/first-setup/StepPanel";
import type { Step } from "@/features/first-setup/api";
import { stepWords } from "@/features/first-setup/stepWords";
import { useFirstScan } from "@/features/first-setup/useFirstScan";
import type { FirstSetup } from "@/features/first-setup/useFirstSetup";
import FirstSetupFolders from "./FirstSetupFolders";
import FirstSetupReady from "./FirstSetupReady";
import FirstSetupTried from "./FirstSetupTried";

interface FirstSetupScreenProps {
  setup: FirstSetup;
  onLater: () => void;
  /** Leave for the Curator's page, once it has started. */
  onCurating: () => void;
}

/** Where a step leads, along the ledge. */
interface Ways {
  back?: Step;
  skip?: Step;
  next?: Step;
}

const NUMBERS: Record<Step, number | null> = {
  folders: 1,
  model: 2,
  sources: 3,
  lists: 4,
  ready: 5,
  tried: null,
};

const FIRST_WORDS: ProposalWords = {
  offer: "Let the Curator suggest lists",
  stop: "Stop, and use the starter lists",
  keep: "Use the starter lists",
};

/** The first-time setup, one step at a time, with the panels of Artwall setup. */
export default function FirstSetupScreen({
  setup,
  onLater,
  onCurating,
}: FirstSetupScreenProps) {
  const scan = useFirstScan();
  const scanning = scan?.running ?? false;
  const curatorModel = useCuratorModel();
  const proposing = useProposing();
  const [startProblem, setStartProblem] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  // The model was opened while the first scan went on, so it leads back to it.
  const [meanwhile, setMeanwhile] = useState(false);
  const { progress, goTo } = setup;
  const step = progress?.step ?? "folders";
  const leave = (to: Step) => {
    setMeanwhile(false);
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
        {setup.problem && <p role="alert">{setup.problem}</p>}
      </div>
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
            onModel={() => {
              setMeanwhile(true);
              goTo("model");
            }}
          />
        );
      } else if (scan) {
        panel = <FirstSetupFolders />;
        ways = { next: "model" };
      }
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
      ways = model ? { back: "folders", next: on } : { back: "folders", skip: on };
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
    case "tried":
      panel = (
        <FirstSetupTried
          ids={progress?.tried ?? []}
          busy={starting}
          onContinue={startCurating}
          onChange={() => goTo("folders")}
        />
      );
      break;
  }
  const { back, skip, next } = ways;

  return (
    <FirstSetupPage
      number={NUMBERS[step]}
      words={stepWords(step, {
        model,
        scanning,
        pictures: scan?.count ?? null,
      })}
      onBack={back && (() => leave(back))}
      onSkip={skip && (() => leave(skip))}
      onNext={next && (() => leave(next))}
      // The tried works are no step of their own, to leave from.
      onLater={step !== "tried" ? onLater : undefined}
      problem={startProblem ?? setup.problem}
    >
      {panel}
    </FirstSetupPage>
  );
}
