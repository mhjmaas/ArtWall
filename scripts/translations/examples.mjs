// The values that messages with values stand in the spreadsheet with.
//
// A new message needs nothing here. Its examples follow from the types of its values:
// every choice of a value with a few, some counts for a number, and for a text its name
// between braces. No two values of a message have the same one. What reads better with something real has that below, and so does what
// a type does not tell. A code of the server has the examples of codes.json.
//
// Changing one counts as a change of the messages that have it, so somebody has to read
// those again.

/** Works out the words of a code in the language of the message. */
const code = (code, values) => (words) => words.code({ code, values });

const SLOW = code("source-slow", { source: "Rijksmuseum" });
const MOMENT = Date.UTC(2026, 2, 1, 15, 40) / 1000;
const ASLEEP = {
  title: [(words) => words.titled("frame-asleep").title],
  advice: [(words) => words.titled("frame-asleep").advice],
};
const NAMES = ["Klimt", "Monet", "Van Gogh", "Hokusai", "Vermeer"];
const few = (names) => [names.slice(0, 2), names.slice(0, 1), names];

/** All examples of a value by its name, the first of which is the usual one. A function
 * gets the words of the language, which are messages of their own: when those change,
 * only they are read again. */
export const BY_NAME = {
  // Words that the page puts in from elsewhere.
  why: [SLOW],
  step: [code("looking-at-picture", {})],
  note: [code("model-answered", { seconds: 2.3 })],
  notes: ["I found no work with this title."],
  what: ["Title, artist, year"],
  result: ["Done"],
  part: [(words) => words.shared.labels.artRoot],
  kind: [(words) => words.shared.labels.kinds.art],
  position: [(words) => words.shared.places.position(3, 12)],
  place: [(words) => words.shared.places.position(3, 12)],
  frames: [(words) => words.shared.frames(["Living Room"])],
  browsersWords: ["Failed to fetch"],
  // Names, addresses, and files.
  names: few(NAMES),
  // What is chosen in a filter, by its kind.
  "artist chosen": NAMES,
  "collection chosen": ["Boats", "Harbors", "Guest Room", "Quiet Evenings", "Prints"],
  "folder chosen": ["Prints/Japan", "Boats", "Prints/France", "Harbors", "Photos"],
  "style chosen": ["Cubism", "Rococo", "Fauvism", "Pop Art", "Baroque"],
  "tag chosen": ["boats", "night", "snow", "cats", "winter"],
  source: ["Rijksmuseum"],
  sources: few(["Rijksmuseum", "Wikidata", "WikiArt", "The Met"]),
  folder: ["Prints/Japan"],
  path: ["Prints/Japan/The Wave.jpg"],
  // By its code.
  language: ["en"],
  paths: few(["Prints/Japan", "Boats", "Prints/France", "Harbors"]),
  around: ["Prints"],
  section: ["Impressionism"],
  title: ["The Bedroom"],
  name: ["Evening"],
  "source name": ["Rijksmuseum"],
  artist: ["Paul Signac"],
  style: ["Impressionism"],
  words: ["die welle"],
  host: ["museum.example"],
  frame: ["Living Room"],
  sites: few(["museum.example", "gallery.example", "prints.example"]),
  tag: ["night"],
  who: ["Wikidata"],
  rewrittenFrom: ["Wikidata"],
  favorite: ["Living Room"],
  nextFavorite: ["Living Room"],
  model: ["qwen3-vl"],
  address: ["192.168.1.50"],
  format: ["JPEG"],
  example: ["Vincent van Gogh - The Bedroom (1889).jpg"],
  // Years and other numbers that are no counts.
  before: [1600],
  from: [1880],
  to: [1889, 1899],
  width: [4000],
  height: [3000],
  bytes: [3_500_000],
  factor: [1.5],
  percent: [40],
  total: [3902],
  status: [500],
  day: ["2027-01-01"],
  starts_again: ["2027-01-01"],
  // Moments, and how long something takes.
  startedAt: [MOMENT],
  againAt: [MOMENT],
  left: [7200, 1, 30, 60, 600, 200_000],
  eachWork: [12, 1],
};

/** The same for one message, by its place. A code gets a text from the server where only
 * the message knows which texts there are. */
export const BY_MESSAGE = {
  // An empty name stands for something else here.
  "features/adding/folders: holds.asAround": { folder: ["Prints/Japan", ""] },
  "lib/language/labels: called": { folder: ["Prints/Japan", ""] },
  "lib/language/sources: named": { source: ["Rijksmuseum", "Wikidata", ""] },
  "lib/language/sources: opening": { source: ["Rijksmuseum", "Wikidata", ""] },
  "features/adding: added.oneArtist": {
    names: [["Rembrandt van Rijn", "Rembrandt"]],
  },
  "features/edit: savedAsOneArtist": {
    names: [["Rembrandt van Rijn", "Rembrandt"]],
  },
  "features/first-setup: step": { step: [3] },
  "features/first-setup: ready.sources": {
    names: few(["WikiArt", "The Met", "Wikidata"]),
  },
  "features/file-names: detail": { pictures: [30], named: [12, 1] },
  // By their codes, of any language.
  "features/lists: inLanguage": { language: ["en", "nl"] },
  "features/lists: entry.emptied": { language: ["nl"], others: [["en"], ["en", "de"]] },
  "features/lists: review.leftOut": { names: few(["Rococo", "Cubism", "Fauvism"]) },
  "features/lists: review.arePutBack": { names: few(["Rococo", "Cubism", "Fauvism"]) },
  "features/curator/language: test.writes": {
    language: ["nl"],
    note: [code("translation-not-saved", {})],
  },
  "features/curator/language: test.notTriedIn": { language: ["nl"] },
  "lib/language/forms: emptied": {
    language: ["nl"],
    others: [["en"], ["en", "de"]],
  },
  "lib/language: frames": { names: few(["Living Room", "Kitchen", "Studio"]) },
  "features/detail: file.modifiedAt": { seconds: [MOMENT] },
  "features/frames: trial.problem": ASLEEP,
  "features/frames: removal.failed": ASLEEP,
  "features/sending: notSent": ASLEEP,
  "lib/language/codes: lookup.source-works": {
    facts: [["Vincent van Gogh", "1889"]],
    lacks: [["title", "artist", "year", "style", "description", "picture"], []],
  },
  "lib/language/codes: lookup.address-slow": {
    address: ["search", "details", "picture", "list", "page", "article", "sign-in"],
  },
  "lib/language/codes: web-search.web-service-slow": {
    service: ["tavily", "searxng"],
  },
  "lib/language/codes: curator-steps.facts-taken": {
    taken: [
      [{ facts: ["title", "artist", "year"], site: "museum.example" }],
      [
        { facts: ["title"], site: "museum.example" },
        { facts: ["year"], site: "gallery.example" },
      ],
    ],
  },
};
