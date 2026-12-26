import { useEffect, useRef, useState, type RefObject } from "react";
import {
  broughtTo,
  pointAt,
  WIDEST,
  zoomedTo,
  type Crop,
  type Place,
  type Size,
} from "./geometry";
import type { Cropping } from "./useCrop";

/** How much the wheel zooms for each pixel that it would scroll. */
const WHEEL_ZOOM = 0.0022;
/** Browsers tell a pinch on a trackpad as a wheel with Ctrl, in smaller steps. */
const PINCH_ZOOM = 0.01;
const LINE_PIXELS = 16;
const PAGE_PIXELS = 800;
/** Two taps this soon after each other, and this close, are a double one. */
const DOUBLE_TAP_MS = 320;
const DOUBLE_CLICK_MS = 500;
const DOUBLE_TAP_PIXELS = 24;
/** A finger that moves further than this drags. */
const TAP_PIXELS = 8;

interface Spot {
  x: number;
  y: number;
}

/** What the fingers hold, from when one came down or was lifted. */
interface Grip {
  /** The point of the picture in the middle between them. */
  point: Place;
  apart: number;
  zoom: number;
  /** The crop that it led to last. Any other one was made in another way since. */
  led: Crop;
}

interface Tap extends Spot {
  at: number;
}

/** Safari on a Mac tells a pinch in a way of its own. */
interface PinchEvent extends UIEvent {
  scale: number;
  clientX: number;
  clientY: number;
}

const isPinch = (event: Event): event is PinchEvent =>
  "scale" in event && "clientX" in event && "clientY" in event;

const apart = (a: Spot, b: Spot) => Math.hypot(a.x - b.x, a.y - b.y);

function wheelPixels({ deltaY, deltaMode }: WheelEvent): number {
  if (deltaMode === WheelEvent.DOM_DELTA_LINE) {
    return deltaY * LINE_PIXELS;
  }
  return deltaMode === WheelEvent.DOM_DELTA_PAGE ? deltaY * PAGE_PIXELS : deltaY;
}

/** Between the first two fingers, or at the only one. */
function middleOf([first, second = first]: Spot[]): Spot & { apart: number } {
  return {
    x: (first.x + second.x) / 2,
    y: (first.y + second.y) / 2,
    // Two fingers in one spot are not infinitely far from what comes next.
    apart: Math.max(1, apart(first, second)),
  };
}

/**
 * Move and zoom a crop with a mouse, a trackpad, or fingers on an element. The screen is
 * what the crop fills. Returns whether the picture is held.
 */
export function useCropGestures(
  areaRef: RefObject<HTMLElement | null>,
  screenRef: RefObject<HTMLElement | null>,
  { isOn, size, change }: Cropping,
): boolean {
  const [held, setHeld] = useState(false);
  const latestRef = useRef<{ size: Size; change: Cropping["change"] }>({
    size,
    change,
  });
  latestRef.current = { size, change };

  useEffect(() => {
    const area = areaRef.current;
    const screen = screenRef.current;
    if (!isOn || !area || !screen) {
      return;
    }
    const fingers = new Map<number, Spot>();
    let grip: Grip | null = null;
    // Where the finger came down that may be tapping.
    let pressed: Spot | null = null;
    let lastTap: Tap | null = null;
    let pinched = 1;

    const placeOf = ({ x, y }: Spot): Place => {
      const box = screen.getBoundingClientRect();
      return { x: (x - box.left) / box.width, y: (y - box.top) / box.height };
    };
    const zoomBy = (factor: number, at: Spot) => {
      const { size, change } = latestRef.current;
      change(
        (crop) => zoomedTo(size, crop, crop.zoom * factor, placeOf(at)),
        null,
      );
    };
    const spotOf = ({ clientX, clientY }: PointerEvent | WheelEvent | PinchEvent) => ({
      x: clientX,
      y: clientY,
    });

    const press = (event: PointerEvent) => {
      if (event.button !== 0) {
        return;
      }
      // It goes on when it leaves the Frame, and ends wherever it is let go.
      area.setPointerCapture(event.pointerId);
      const spot = spotOf(event);
      pressed = fingers.size === 0 ? spot : null;
      fingers.set(event.pointerId, spot);
      grip = null;
      setHeld(true);
    };

    const letGo = (event: PointerEvent) => {
      if (fingers.delete(event.pointerId)) {
        // The other finger holds the picture where it is now.
        grip = null;
        setHeld(fingers.size > 0);
      }
    };

    const move = (event: PointerEvent) => {
      if (!fingers.has(event.pointerId)) {
        return;
      }
      if (event.buttons === 0) {
        letGo(event);
        return;
      }
      const before = middleOf([...fingers.values()]);
      const spot = spotOf(event);
      fingers.set(event.pointerId, spot);
      if (pressed && apart(pressed, spot) > TAP_PIXELS) {
        pressed = null;
      }
      const now = middleOf([...fingers.values()]);
      const { size, change } = latestRef.current;
      change((crop) => {
        if (grip?.led !== crop) {
          grip = {
            point: pointAt(size, crop, placeOf(before)),
            apart: before.apart,
            zoom: crop.zoom,
            led: crop,
          };
        }
        const zoom = (grip.zoom * now.apart) / grip.apart;
        grip.led = broughtTo(size, grip.point, placeOf(now), zoom);
        return grip.led;
      }, null);
    };

    const lift = (event: PointerEvent) => {
      const isTap = pressed !== null && fingers.size === 1;
      letGo(event);
      if (!isTap) {
        lastTap = null;
        return;
      }
      const tap = { ...spotOf(event), at: event.timeStamp };
      const soon =
        event.pointerType === "mouse" ? DOUBLE_CLICK_MS : DOUBLE_TAP_MS;
      if (
        !lastTap ||
        tap.at - lastTap.at > soon ||
        apart(tap, lastTap) > DOUBLE_TAP_PIXELS
      ) {
        lastTap = tap;
        return;
      }
      lastTap = null;
      const { size, change } = latestRef.current;
      change(
        (crop) =>
          crop.zoom > 1.05
            ? zoomedTo(size, crop, WIDEST.zoom)
            : zoomedTo(size, crop, 2, placeOf(tap)),
        "ink",
      );
    };

    const turnWheel = (event: WheelEvent) => {
      event.preventDefault();
      const step = event.ctrlKey ? PINCH_ZOOM : WHEEL_ZOOM;
      zoomBy(Math.exp(-wheelPixels(event) * step), spotOf(event));
    };

    const pinch = (event: Event) => {
      event.preventDefault();
      // On a touch screen, Safari tells of the fingers as well.
      if (!isPinch(event) || fingers.size > 0) {
        return;
      }
      if (event.type === "gesturechange") {
        zoomBy(event.scale / pinched, spotOf(event));
      }
      pinched = event.scale;
    };

    const listening = new AbortController();
    const { signal } = listening;
    area.addEventListener("pointerdown", press, { signal });
    area.addEventListener("pointermove", move, { signal });
    area.addEventListener("pointerup", lift, { signal });
    area.addEventListener("lostpointercapture", letGo, { signal });
    // React listens to the wheel without being able to keep the page from scrolling.
    area.addEventListener("wheel", turnWheel, { signal, passive: false });
    area.addEventListener("gesturestart", pinch, { signal });
    area.addEventListener("gesturechange", pinch, { signal });
    return () => {
      listening.abort();
      setHeld(false);
    };
  }, [isOn, areaRef, screenRef]);
  return held;
}
