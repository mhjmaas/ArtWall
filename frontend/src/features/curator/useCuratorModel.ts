import { useEffect, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import {
  asError,
  inWords,
  reasonOf,
  refusedFields,
} from "@/lib/requestErrors";
import type { Told } from "@/lib/told";
import {
  chooseModelAnyway,
  removeModel,
  requestModel,
  saveModel,
  testModel,
  type CuratorModel,
  type ModelSettings,
} from "./api";
import { messages } from "./language/messages";
import type { ModelLink } from "./modelLink";
import { useModelLink } from "./useModelLink";

export interface CuratorModelState {
  /** Null until it has loaded. */
  model: CuratorModel | null;
  loadError: string | null;
  /** What is wrong with the settings that were not saved, by field. */
  problems: Partial<Record<string, string>>;
  /** Why the last change was not saved, when no field can tell. */
  changeError: string | null;
  /** Save these settings with the others as stored, and tell whether it worked. */
  save: (changes: Partial<ModelSettings>) => Promise<boolean>;
  remove: () => void;
  /** How often the model was removed, which starts its form again. */
  removals: number;
  /** Whether Artwall is connected to its address. */
  link: ModelLink;
  /** Connect to the stored address again. */
  connectAgain: () => void;
  testing: boolean;
  testError: string | null;
  runTest: () => void;
  chooseAnyway: () => void;
}

/** Load the Curator's model, and save each change as soon as it is made. */
export function useCuratorModel(): CuratorModelState {
  const [model, setModel] = useState<CuratorModel | null>(null);
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [loadError, setLoadError] = useState<Error | null>(null);
  const [problems, setProblems] = useState<Partial<Record<string, Told>>>({});
  const [changeError, setChangeError] = useState<{
    failed: "notSaved" | "notRemoved";
    reason: Error;
  } | null>(null);
  const [testing, setTesting] = useState(false);
  const [testError, setTestError] = useState<{
    ran: boolean;
    reason: Error;
  } | null>(null);
  const [removals, setRemovals] = useState(0);
  // As it is stored after the changes so far, for the next one to go on from.
  const latestRef = useRef<CuratorModel | null>(null);
  // One change at a time, in the order they were made, and a test after them.
  const changingRef = useRef<Promise<unknown>>(Promise.resolve());
  const { link, lookUp } = useModelLink();
  // The address that was looked up last.
  const addressRef = useRef("");
  const connect = (address: string) => {
    addressRef.current = address;
    lookUp(address);
  };

  const keep = (latest: CuratorModel) => {
    latestRef.current = latest;
    setModel(latest);
  };

  useEffect(() => {
    const controller = new AbortController();
    requestModel(controller.signal).then(
      (loaded) => {
        keep(loaded);
        connect(loaded.address);
      },
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setLoadError(asError(reason));
        }
      },
    );
    return () => controller.abort();
  }, []);

  /** Run a request after the changes before it. */
  const inTurn = <T>(request: () => Promise<T>): Promise<T> => {
    const done = changingRef.current.then(request);
    changingRef.current = done.catch(() => undefined);
    return done;
  };

  const save = (changes: Partial<ModelSettings>) =>
    inTurn(async () => {
      if (!latestRef.current) {
        return false;
      }
      try {
        const { address, model, show_pictures, at_once } = latestRef.current;
        const saved = await saveModel({
          address,
          model,
          show_pictures,
          at_once,
          ...changes,
        });
        keep(saved);
        setProblems({});
        setChangeError(null);
        if (saved.address !== addressRef.current || "key" in changes) {
          connect(saved.address);
        }
        return true;
      } catch (reason: unknown) {
        const found = refusedFields(reason);
        setProblems(found);
        setChangeError(
          Object.keys(found).length > 0
            ? null
            : { failed: "notSaved", reason: asError(reason) },
        );
        return false;
      }
    });

  const whyNotTested = ({ ran, reason }: { ran: boolean; reason: Error }) => {
    const why = reasonOf(reason, shared);
    return ran ? why : words.test.notRun(why);
  };

  return {
    model,
    loadError: loadError && reasonOf(loadError, shared),
    problems: inWords(problems, shared),
    changeError:
      changeError &&
      words.model[changeError.failed](reasonOf(changeError.reason, shared)),
    save,
    remove: () =>
      void inTurn(async () => {
        try {
          await removeModel();
          keep(await requestModel());
          setProblems({});
          setRemovals((count) => count + 1);
          connect("");
        } catch (reason: unknown) {
          setChangeError({ failed: "notRemoved", reason: asError(reason) });
        }
      }),
    removals,
    link,
    connectAgain: () => model && connect(model.address),
    testing,
    testError: testError && whyNotTested(testError),
    runTest: () => {
      setTesting(true);
      setTestError(null);
      void inTurn(async () => {
        try {
          const { problem } = await testModel();
          const tested = await requestModel();
          keep(tested);
          if (problem) {
            // What was looked up before may no longer be so.
            connect(tested.address);
          }
        } catch (reason: unknown) {
          setTestError({ ran: false, reason: asError(reason) });
        } finally {
          setTesting(false);
        }
      });
    },
    chooseAnyway: () =>
      void inTurn(async () => {
        try {
          keep(await chooseModelAnyway());
        } catch (reason: unknown) {
          setTestError({ ran: true, reason: asError(reason) });
        }
      }),
  };
}
