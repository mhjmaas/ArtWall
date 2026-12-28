import type { ReactNode } from "react";
import { named, opening } from "@/lib/language/sources/en";
import { english } from "@/lib/language/writing";

const { all } = english;

export const en = {
  title: "Look it up",
  sources: "Sources",
  search: "Search",
  words: "Words to search for",
  results: "Results",
  searchAgain: "Search again",
  /** How the search is going, and what there is to do. */
  status: {
    searching: "Searching…",
    noWords: "Enter a title or an artist to search for.",
    sourcesChanged: "Search again to use the sources that are on now.",
    searchingIn: (sources: string[]) =>
      `Searching ${all(sources.map(named))}…`,
    pick: "Pick the one that matches your picture.",
    pickMeanwhile: (sources: string[]) =>
      `Pick the one that matches your picture. Still searching ${all(sources.map(named))}…`,
    nothing: "Nothing found. Try fewer words, or only the title.",
  },
  /** Above the results, when some sources got the title in a language that they have. */
  searchedFor: (
    sources: string[],
    words: string,
    inItsLanguage: (words: string) => ReactNode,
  ) => (
    <>
      Searched {all(sources.map(named))} for “{inItsLanguage(words)}”.
    </>
  ),
  /** What the Curator considered for the artwork. */
  considered: {
    loading: "Loading what the Curator considered…",
    pick: "The Curator considered these. Pick the one that matches your picture, or search again.",
    nothing:
      "The Curator considered nothing that is still there. Search again.",
    notLoaded: (why: string) =>
      `What the Curator considered could not be loaded. ${why}`,
  },
  noSource: (link: (words: string) => ReactNode) => (
    <>No source is switched on. Turn one on under {link("Metadata sources")}.</>
  ),
  sourcesNotLoaded: (why: string) => `The sources could not be loaded. ${why}`,
  notSearched: (source: string) => `${opening(source)} could not be searched.`,
  untitled: "Untitled",
  noPicture: "No picture",
  pictureNotShared: "Picture not shared",
  /** The way to the source's own page. Only a screen reader tells the rest. */
  seeAt: (
    source: string,
    title: string,
    unseen: (words: string) => ReactNode,
  ) => (
    <>
      See it at {named(source)}
      {unseen(`: ${title}, opens in a new tab`)}
    </>
  ),
  /** The details that a result still lacks. */
  loadingDetails: "Loading its style and description…",
  detailsNotLoaded: (why: string) =>
    `Its style and description could not be loaded. ${why}`,
  /** What stands at a field that is saved when it is left. */
  notSaved: (why: string) => `This could not be saved. ${why}`,
};
