import { english } from "@/lib/language/writing";

const { counted, number, plural } = english;

const works = { one: "work", other: "works" };
const HINT =
  "A Samsung The Frame from 2020 or later, on the same network as Artwall.";
const ENTER = "Enter the address. Artwall then looks for your Frame there.";

/** The works that Artwall sent to a Frame. */
interface SentWorks {
  count: number;
  /** The TV cannot be asked to delete them. */
  isUnreachable: boolean;
  /** Some of them stay on the TV in any case. */
  someStay: boolean;
}

function aboutWorks({ count, isUnreachable, someStay }: SentWorks): string {
  if (count === 0) {
    return "Nothing that Artwall sent is on it.";
  }
  if (isUnreachable) {
    return `The TV cannot be reached, so ${counted(count, works)} that Artwall sent ${plural(count, { one: "stays", other: "stay" })} on it.`;
  }
  const there = `${counted(count, works)} that Artwall sent ${plural(count, { one: "is", other: "are" })} still on it.`;
  return someStay
    ? `${there} What is on its screen, and favorites on the TV, stay in any case.`
    : there;
}

export const en = {
  /** How Settings shows the Frames. */
  part: {
    name: "Your Frames",
    notConnected: "Not connected",
    /** The favorite, and how many others there are. */
    several: (favorite: string, others: number) =>
      `${favorite} and ${number(others)} more`,
    /** For none or one, and for several. */
    first: { title: "Your Frame", hint: HINT },
    all: {
      title: "Your Frames",
      hint: "Your art goes straight to these TVs, over your own network.",
    },
  },
  notLoaded: (why: string) => `Your Frames could not be loaded. ${why}`,
  private: "Your art goes to this TV only, over your own network.",
  address: {
    label: "Address of the TV",
    help: "On the TV, open Settings and then the network status. The address is under IP settings.",
  },
  name: {
    label: "What do you call it?",
    said: (name: string) => `Artwall then says “Now on the ${name}”.`,
  },
  /** The picture of the TV. */
  screen: {
    asks: "Your TV asks whether Artwall may connect. Allow is chosen.",
    shows: (title: string) => `Now on your Frame: ${title}`,
    dark: "Your Frame, still dark",
    question: "Allow Artwall to connect?",
    allow: "Allow",
    deny: "Deny",
    ready: "Ready for your art",
  },
  tiles: {
    label: "Your Frames",
    question: "Allow Artwall?",
    new: "New Frame",
    notConnected: "Not connected yet",
    add: "Add a Frame",
    doNotAdd: "Do not add it",
  },
  /** How far connecting a TV is. */
  link: {
    askAgain: "Ask again",
    connect: "Connect",
    stop: "Stop",
    at: (address: string) => `At ${address}.`,
    looking: "Looking for your Frame…",
    connected: "Connected",
    moved: "This is the same TV, at its new address.",
    asleep: {
      title: "This Frame is asleep",
      more: "Turn it on with the remote, and try again.",
    },
    silent: {
      title: "This Frame does not answer",
      more: "It may be off. If it is on, it may have a new address: look it up on the TV, and enter it above.",
    },
    forgotten: {
      title: "This Frame does not accept Artwall any more",
      more: "Ask again, and choose Allow with the remote.",
    },
    none: { title: "Not connected yet", more: ENTER },
    another: { title: "Another address", more: ENTER },
    found: (name: string) => `Found ${name}`,
    foundNew: "Take the remote. The TV is going to ask whether Artwall may connect.",
    foundOther: (frame: string) =>
      `This is not your ${frame}. Connect it, and it becomes a Frame of its own.`,
    asking: {
      title: "Look at your TV",
      more: "Choose Allow with the remote. The question goes away by itself after a while.",
    },
  },
  trial: {
    offer: {
      title: "See it work",
      more: "Shows one of your works. The TV goes to art mode for it.",
    },
    show: "Show a work",
    showing: {
      title: "Sending one of your works…",
      more: "This takes a few seconds.",
    },
    shown: (title: string) => ({
      title: `${title} is on it now`,
      more: "Take it off, and the TV shows what was there before.",
    }),
    takeOff: "Take it off",
    problem: (title: string, advice: string) => `${title}. ${advice}`,
  },
  favorite: {
    is: "This is your favorite",
    isNote: "Send goes here, until you choose another Frame.",
    isNot: "Send here first",
    isNotNote: (favorite: string) => `Send goes to the ${favorite} now.`,
    choose: "Make it the favorite",
  },
  keep: {
    label: "Works that stay on the TV",
    note: "Artwall deletes the oldest ones it sent, and nothing else on the TV.",
    last: (count: number) => `Last ${number(count)}`,
    all: "All",
  },
  removal: {
    start: (frame: string) => `Remove the ${frame}`,
    title: (frame: string) => `Remove the ${frame}?`,
    /** What becomes of the works that Artwall sent, and which Frame is the favorite
     * then, if another one becomes that. */
    about: (works: SentWorks, nextFavorite: string | null) =>
      [
        aboutWorks(works),
        nextFavorite && `The ${nextFavorite} becomes your favorite.`,
      ]
        .filter(Boolean)
        .join(" "),
    deleting: "Deleting the works…",
    remove: "Remove it",
    keepWorks: "Remove it, keep the works",
    withWorks: (count: number) =>
      plural(count, {
        one: "Remove it and 1 work",
        other: `Remove it and the ${number(count)} works`,
      }),
    failed: (title: string, advice: string) =>
      `It was not removed. ${title}. ${advice}`,
  },
};
