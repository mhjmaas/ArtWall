import { useEffect, useRef, useState } from "react";
import { fieldProblems, reasonOf } from "@/lib/api";
import {
  chooseModelAnyway,
  removeModel,
  requestModel,
  requestNames,
  saveModel,
  testModel,
  type CuratorModel,
  type ModelSettings,
} from "./api";

export interface CuratorModelState {
  /** Null until it has loaded. */
  model: CuratorModel | null;
  loadError: string | null;
  /** What is wrong with the settings that were not saved, by field. */
  problems: Partial<Record<string, string>>;
  /** Why the last change was not saved, when no field can tell. */
  changeError: string | null;
  /** Save the settings, and tell whether they were saved. */
  save: (settings: ModelSettings) => Promise<boolean>;
  remove: () => void;
  /** How often the model was removed, which starts its form again. */
  removals: number;
  /** The names of the models that the address reports. */
  names: string[];
  testing: boolean;
  /** The test was asked for without an address and a model. */
  incomplete: boolean;
  testError: string | null;
  runTest: () => void;
  chooseAnyway: () => void;
}

/** Load the Curator's model, and save each change as soon as it is made. */
export function useCuratorModel(): CuratorModelState {
  const [model, setModel] = useState<CuratorModel | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [problems, setProblems] = useState<Partial<Record<string, string>>>({});
  const [changeError, setChangeError] = useState<string | null>(null);
  const [names, setNames] = useState<string[]>([]);
  const [testing, setTesting] = useState(false);
  const [testError, setTestError] = useState<string | null>(null);
  const [removals, setRemovals] = useState(0);
  const [incomplete, setIncomplete] = useState(false);
  // What was stored last, for a test that waits for the changes before it.
  const latestRef = useRef<CuratorModel | null>(null);
  latestRef.current = model;
  // One change at a time, in the order they were made, and a test after them.
  const changingRef = useRef<Promise<unknown>>(Promise.resolve());
  const askedRef = useRef("");

  /** Suggest the names that a new address reports. */
  const askNames = (address: string) => {
    if (address === askedRef.current) {
      return;
    }
    askedRef.current = address;
    if (!address) {
      setNames([]);
      return;
    }
    requestNames(address).then(
      (found) => askedRef.current === address && setNames(found),
      () => askedRef.current === address && setNames([]),
    );
  };

  useEffect(() => {
    const controller = new AbortController();
    requestModel(controller.signal).then(
      (loaded) => {
        setModel(loaded);
        askNames(loaded.address);
      },
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setLoadError(reasonOf(reason));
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

  const save = (settings: ModelSettings) =>
    inTurn(async () => {
      try {
        const saved = await saveModel(settings);
        latestRef.current = saved;
        setModel(saved);
        setProblems({});
        setChangeError(null);
        if ("key" in settings) {
          // Another key may show other names.
          askedRef.current = "";
        }
        askNames(saved.address);
        return true;
      } catch (reason: unknown) {
        const found = fieldProblems(reason);
        setProblems(found);
        setChangeError(
          Object.keys(found).length > 0
            ? null
            : `The change could not be saved. ${reasonOf(reason)}`,
        );
        return false;
      }
    });

  return {
    model,
    loadError,
    problems,
    changeError,
    save,
    remove: () =>
      void inTurn(async () => {
        try {
          await removeModel();
          setModel(await requestModel());
          setProblems({});
          setRemovals((count) => count + 1);
          askNames("");
        } catch (reason: unknown) {
          setChangeError(`The model could not be removed. ${reasonOf(reason)}`);
        }
      }),
    removals,
    names,
    testing,
    testError,
    incomplete,
    runTest: () => {
      setTesting(true);
      setTestError(null);
      void inTurn(async () => {
        const connected = latestRef.current?.connected === true;
        setIncomplete(!connected);
        if (!connected) {
          setTesting(false);
          return;
        }
        try {
          await testModel();
          setModel(await requestModel());
        } catch (reason: unknown) {
          setTestError(`The test could not be run. ${reasonOf(reason)}`);
        } finally {
          setTesting(false);
        }
      });
    },
    chooseAnyway: () =>
      void inTurn(async () => {
        try {
          setModel(await chooseModelAnyway());
        } catch (reason: unknown) {
          setTestError(reasonOf(reason));
        }
      }),
  };
}
