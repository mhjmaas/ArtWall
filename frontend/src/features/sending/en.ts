export const en = {
  button: {
    send: "Send",
    toFrame: "Send to Frame",
    again: "Send again",
    /** Above the name of one of several Frames. */
    to: "Send to",
    againTo: "Send again to",
    /** The same with its name, for screen readers. */
    toNamed: (frame: string) => `Send to ${frame}`,
    againToNamed: (frame: string) => `Send again to ${frame}`,
    chooseAnother: "Choose another Frame",
  },
  choice: {
    label: "Choose a Frame",
    title: "Send to",
    notChosen: (why: string) => `The Frame could not be chosen. ${why}`,
    hint: "The one you choose becomes your favorite, so Artwall sends there next time too.",
  },
  panel: {
    title: (frame: string) => `Send to the ${frame}`,
    titleWithoutFrame: "Send to Frame",
    hint: "The picture shows how it will look.",
    noFrame: "No Frame is connected yet",
    noFrameHint: "You can already see how a mat looks.",
    noMats:
      "This Frame offers no mats, so the rest of its screen stays black.",
    matsUnknown:
      "This Frame has not told its mats yet, so the work starts without one.",
    loadingMats: "Loading the mats…",
    matsNotLoaded: (why: string) => `The mats could not be loaded. ${why}`,
    mat: "Mat",
    noMat: "None",
    mayDiffer: "This mat may look different on the TV.",
    color: "Color",
    connect: "Connect your Frame",
    sendNow: "Send now",
    sending: "Sending…",
    checkAddress: "Check its address",
    connectAgain: "Connect it again",
  },
  notSent: (frame: string, title: string, advice: string) =>
    `It was not sent to the ${frame}. ${title}. ${advice}`,
  /** The mats that Artwall knows, by what the TV calls them. */
  matTypes: {
    modernthin: "Thin",
    modern: "Medium",
    shadowbox: "Shadowbox",
    modernwide: "Wide",
    flexible: "Flexible",
  },
  matColors: {
    polar: "Polar",
    warm: "Warm",
    antique: "Antique",
    sand: "Sand",
    apricot: "Apricot",
    sage: "Sage",
    seafoam: "Seafoam",
    turquoise: "Turquoise",
    skyblue: "Sky blue",
    navy: "Navy",
    lavender: "Lavender",
    byzantine: "Byzantine",
    redorange: "Red orange",
    // As Samsung spells it.
    burgandy: "Burgundy",
    burgundy: "Burgundy",
    neutral: "Neutral",
    black: "Black",
  },
};
