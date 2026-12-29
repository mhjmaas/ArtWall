import { openEvents } from "@/lib/api";

const RECONNECT_MS = 3000;

/** Follow what the server tells at an address, from what it tells now on, until the
 * function that this returns is called. What is no JSON is left out, because the next
 * event tells it again. */
export function followEvents(
  url: string,
  onTold: (told: unknown) => void,
): () => void {
  let source: EventSource;
  let reconnectTimer: number | undefined;
  const connect = () => {
    source = openEvents(url);
    source.onmessage = (event: MessageEvent<string>) => {
      let told: unknown;
      try {
        told = JSON.parse(event.data);
      } catch {
        return;
      }
      onTold(told);
    };
    source.onerror = () => {
      // Browsers try again by themselves, unless something else answered.
      if (source.readyState === EventSource.CLOSED) {
        reconnectTimer = window.setTimeout(connect, RECONNECT_MS);
      }
    };
  };
  connect();
  return () => {
    window.clearTimeout(reconnectTimer);
    source.close();
  };
}
