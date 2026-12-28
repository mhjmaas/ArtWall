import type { WordsOf } from "@/lib/language/codes/list";
import { english } from "@/lib/language/writing";

const { number, titled } = english;

/** Connecting Frames, and sending to them. */
export const sending: WordsOf<"sending"> = {
  "practice-sent":
    "Practice send finished. No TV was contacted, because no Frame is connected yet.",
  "now-on-frame": ({ frame }) => `Now on the ${frame}.`,
  "mat-not-there": "This mat does not exist.",
  "frame-not-connected": "This Frame is not connected any more.",
  "frame-name-missing": "Give it a name.",
  "frame-name-too-long": ({ most }) => `Use ${number(most)} characters at most.`,
  "frame-name-taken": "Another Frame has this name.",
  "frames-unreadable": ({ file }) =>
    `Your Frames in ${file} could not be read.`,
  "frames-not-stored": "Your Frames could not be stored.",
  "tv-address-not-accepted": titled({
    title: "This is not an address",
    advice: "Enter an address such as 192.168.1.50.",
  }),
  "nothing-at-address": titled({
    title: "Nothing answers at this address",
    advice: "Check it, and whether the TV is on.",
  }),
  "tv-is-no-frame": titled({
    title: "This TV is not a Frame",
    advice: "Artwall can only send art to a Samsung The Frame.",
  }),
  "tv-connected-already": ({ frame }) =>
    titled({
      title: "You already have this TV",
      advice: `It is your ${frame}.`,
    }),
  "other-tv-at-address": ({ frame }) =>
    titled({
      title: "Another TV answers at this address",
      advice: `Your ${frame} may have a new one. Look it up on the TV.`,
    }),
  "connecting-denied": titled({
    title: "The TV did not allow Artwall",
    advice:
      "Ask again, and choose Allow. If the TV no longer asks, look in its settings for the devices that may connect, and allow Artwall there.",
  }),
  "connecting-unanswered": titled({
    title: "The question on the TV got no answer",
    advice: "Ask again, and choose Allow with the remote.",
  }),
  "connecting-stopped": "Artwall does not wait for the TV any more.",
  "frame-refuses-art": titled({
    title: "This Frame does not let Artwall send art",
    advice: "Turn the TV off and on, and try again.",
  }),
  "frame-asleep": titled({
    title: "This Frame is asleep",
    advice: "Turn it on with the remote, and try again.",
  }),
  "frame-silent": titled({
    title: "This Frame does not answer",
    advice: "Is it on? Your mat is kept.",
  }),
  "frame-forgot-artwall": titled({
    title: "This Frame does not accept Artwall any more",
    advice: "Connect it again, and choose Allow on the TV.",
  }),
  "frame-refused-work": titled({
    title: "This Frame refused the work",
    advice: "Try again, or turn the TV off and on first.",
  }),
  "frame-too-slow": titled({
    title: "This Frame took too long",
    advice: "It may still be busy. Try again in a moment.",
  }),
  "work-not-shown": titled({
    title: "This Frame does not show the work",
    advice: "It has the picture, but shows something else. Try again.",
  }),
  "works-not-deleted": titled({
    title: "This Frame did not delete all the works",
    advice: "Try again, or remove it and keep the works.",
  }),
  "work-unreadable": titled({
    title: "This picture could not be read",
    advice: "Is the drive with your art connected?",
  }),
  "no-works-to-show": titled({
    title: "There is no work to show yet",
    advice: "Artwall has to find your art first.",
  }),
};
