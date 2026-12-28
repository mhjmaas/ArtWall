import type { en } from "./en";

export const nl: typeof en = {
  model: {
    name: "Model van de Curator",
    title: "Het model van de Curator",
    hint: "Op een eigen computer of bij een online dienst. Het moet werken met het OpenAI-formaat.",
    notConnected: "Niet verbonden",
  },
  log: {
    name: "Logboek van de Curator",
    title: "Logboek van de Curator",
    hint: "Alles wat de Curator en het model zeiden en deden, stap voor stap. Het blijft op deze computer.",
    on: "Aan, de laatste 100 taken",
    off: "Uit",
  },
};
