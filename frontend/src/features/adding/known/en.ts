const returns =
  "It was missing. Adding it brings the work back, with everything known about it.";

export const en = {
  hangs: {
    title: "This picture is on your wall already",
    whole: "Artwall does not add it twice. You can add a crop of it.",
    crop: "The crop hangs beside it, as a work of its own.",
  },
  returns: {
    title: "Artwall knows this picture",
    text: returns,
    folderGone: (folder: string) =>
      `${returns} Its folder, “${folder}”, is not there now.`,
  },
  alike: {
    looking: "Checking whether you have this already…",
    title: "You may have this already",
    text: "You can add this one too, as a work of its own.",
  },
  useDetails: "Use its details",
  undo: "Undo",
  open: "Open it",
};
