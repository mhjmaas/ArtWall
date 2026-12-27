import { useEffect, useRef, useState } from "react";
import { reasonOf } from "@/lib/requestErrors";
import { requestNames } from "./api";
import type { ModelLink } from "./modelLink";

/** Connect to the address of a model, and look up which models it has. */
export function useModelLink(): {
  link: ModelLink;
  /** Look it up now, in the place of a lookup that is still going on. */
  lookUp: (address: string) => void;
} {
  const [link, setLink] = useState<ModelLink>({ state: "none" });
  const latestRef = useRef<AbortController | null>(null);
  useEffect(() => () => latestRef.current?.abort(), []);

  const lookUp = (address: string) => {
    latestRef.current?.abort();
    if (!address) {
      setLink({ state: "none" });
      return;
    }
    const { signal } = (latestRef.current = new AbortController());
    setLink({ state: "busy", address });
    const show = (found: ModelLink) => !signal.aborted && setLink(found);
    requestNames(address, signal).then(
      ({ names, problem }) =>
        show(
          problem
            ? { state: "trouble", problem }
            : { state: "connected", names },
        ),
      (reason: unknown) =>
        show({
          state: "trouble",
          problem: {
            part: null,
            message: "The models could not be looked up",
            advice: reasonOf(reason),
          },
        }),
    );
  };

  return { link, lookUp };
}
