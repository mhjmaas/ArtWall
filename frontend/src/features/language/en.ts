export const en = {
  /** How Settings shows this part. */
  part: {
    /** Also stands before the language in the menu when that is another one than English,
     * so that somebody who cannot read it finds the way back. */
    name: "Language",
    title: "Language",
    hint: "For everything in Artwall, and for what the Curator writes.",
  },
  /** In the first step of the first-time setup, before a language could be found. */
  noAnswer:
    "Artwall does not answer yet. You can go on, and change the language later.",
  notChosen: (why: string) => `The language could not be changed. ${why}`,
};
