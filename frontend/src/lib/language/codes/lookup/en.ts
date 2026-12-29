import type { WordsOf } from "@/lib/language/codes/list";
import { opening } from "@/lib/language/sources/en";
import { english } from "@/lib/language/writing";

const { clockTime, duration, number } = english;

/** The addresses of a source that can go wrong, by what they are for. */
const ADDRESSES: Partial<Record<string, string>> = {
  search: "The search address",
  details: "The details address",
  picture: "The picture address",
  list: "The list address",
  page: "The page address",
  article: "The article address",
  "sign-in": "The sign-in address",
};

/** What an address of a source does wrong. */
const wrong = (address: string, why: string) =>
  `${ADDRESSES[address] ?? "The address"} did not work: ${why}`;

/** The names in an answer, which help to find the right one. */
const itHas = (names: string[]) =>
  names.length > 0 ? ` It has: ${names.join(", ")}.` : "";

/** Only the Rijksmuseum has an article where a sentence starts with it. */
const theSource = (source: string) =>
  source === "Rijksmuseum" ? "The Rijksmuseum" : opening(source);

export const lookup: WordsOf<"lookup"> = {
  "source-removed": "This source was removed.",
  "source-built-in": ({ source }) => `${source} is built in, so it stays.`,
  "source-name-taken": "Another source has this name.",
  "source-switched-off": "This source is switched off.",
  "sources-unreadable": ({ file }) =>
    `The sources in ${file} could not be read.`,
  "sources-not-stored": "The sources could not be stored.",
  "contact-unreadable": ({ file }) =>
    `The contact address in ${file} could not be read.`,
  "contact-not-stored": "The contact address could not be stored.",
  "result-not-there": "There is no such result. Search again.",
  "result-picture-not-there": "There is no such picture.",
  "result-picture-too-large": "The picture is too large.",
  "result-picture-unreadable": "The picture could not be read.",
  "search-words-missing": "Enter words to search for.",
  "email-address-not-accepted":
    "Enter an email address, such as you@example.org.",
  "number-not-accepted": ({ most }) =>
    `Enter a number from 1 to ${number(most)}.`,
  "at-once-not-accepted": ({ most }) => `Choose from 1 to ${number(most)}.`,
  "search-address-missing": "Enter a search address.",
  "address-not-complete":
    "Enter a complete address, starting with https:// or http://.",
  "address-has-password":
    "Leave the user name and password out of the address.",
  "server-not-in-address":
    "The name of the server has to be in the address itself.",
  "place-missing": ({ place }) => `Put ${place} in the address.`,
  "place-unknown": ({ place }) =>
    `Only ${place} and {key} can be filled in here.`,
  "results-path-not-accepted":
    "Enter a field such as data, or a path such as data.items.",
  "title-field-missing": "Enter the field that has the title.",
  "field-not-accepted":
    "Enter a field such as title, or a path such as tags[].term.",
  "header-name-not-accepted":
    "A name has only letters, digits, and - without spaces.",
  "header-is-artwalls": "Artwall sets this header itself. Choose another.",
  "header-value-not-accepted": ({ most }) =>
    `A value has only letters, digits, signs and spaces, at most ${number(most)}.`,
  "header-name-missing": "Enter the name of the header too.",
  "header-value-missing": "Enter the value of the header.",
  "key-for-other-server":
    "The address goes to another server now. Enter the key again, or remove it.",
  "source-works": ({ title, facts, lacks }) => {
    const first = [title || "Untitled", ...facts].join(", ");
    const works = `It works. First result: ${first}.`;
    return lacks.length > 0
      ? `${works} No result has this: ${lacks.join(", ")}.`
      : works;
  },
  "source-found-nothing": ({ words }) =>
    `It answers, but found nothing for “${words}”. Try other words.`,
  "source-busy": ({ source, seconds }) =>
    `${opening(source)} is busy. Try again in ${duration(seconds)}.`,
  "source-spent": ({ source, again_at: time }) =>
    `${opening(source)} can be asked again at ${clockTime(time)}.`,
  "source-slow": ({ source }) => `${opening(source)} took too long to answer.`,
  "source-refuses": ({ source }) =>
    `${opening(source)} refused to answer. Try again later.`,
  "source-unreachable": ({ source }) =>
    `${opening(source)} could not be reached. Try again later.`,
  "source-answer-unexpected": ({ source }) =>
    `${theSource(source)} did not answer as expected. Try again later.`,
  "key-place-empty": "The address has a place for an API key. Enter one.",
  "key-refused": ({ host }) =>
    `The API key did not work: ${host} did not accept it.`,
  "key-may-be-needed": ({ address, host }) =>
    `${host} refused the ${address}. It may need an API key.`,
  "wikiart-keys-missing":
    "WikiArt needs your free keys. Add them under Metadata sources.",
  "wikiart-keys-refused":
    "WikiArt does not accept your keys. Copy them again under Metadata sources.",
  "wikiart-off-without-keys": "WikiArt needs your free keys first.",
  "keys-checks-spent": ({ source, again_at: time }) =>
    `${opening(source)} can check keys again at ${clockTime(time)}.`,
  "address-invalid": ({ address }) =>
    wrong(address, "it is not a valid address."),
  "address-refuses": ({ address, host }) =>
    wrong(address, `${host} refused to answer.`),
  "address-empty": ({ address, host }) =>
    wrong(address, `${host} has nothing there.`),
  "address-error": ({ address, host, status }) =>
    wrong(address, `${host} answered with error ${status}.`),
  "address-slow": ({ address, host }) =>
    wrong(address, `${host} took too long to answer.`),
  "address-unreachable": ({ address, host }) =>
    wrong(address, `${host} could not be reached.`),
  "address-not-json": ({ address, host }) =>
    wrong(address, `${host} did not answer with JSON.`),
  "address-too-much": ({ address, host }) =>
    wrong(address, `${host} sent too much at once.`),
  "address-compressed": ({ address, host }) =>
    wrong(
      address,
      `${host} sent a compressed answer, which was not asked for.`,
    ),
  "address-damaged": ({ address, host }) =>
    wrong(address, `${host} sent a compressed answer that is damaged.`),
  "address-leads-nowhere": ({ address, host }) =>
    wrong(address, `${host} leads to something that is not a web address.`),
  "address-sends-key-on": ({ address, host }) =>
    wrong(address, `${host} wants to send the API key on to another server.`),
  "address-redirects": ({ address, host }) =>
    wrong(address, `${host} redirects too many times.`),
  "address-not-usual": ({ address, host }) =>
    wrong(address, `${host} is not at a usual address of a website.`),
  "address-not-public": ({ address, host }) =>
    wrong(address, `${host} leads to an address that is not public.`),
  "details-not-there":
    "The details address did not work: it does not lead to a result.",
  "results-not-there": ({ path, names }) =>
    `The result list did not work: there is no list at “${path}”.${itHas(names)}`,
  "results-not-itself": ({ names }) =>
    `The result list did not work: there is no list in the answer itself.${itHas(names)}`,
  "results-without-id": ({ path }) =>
    `The result list did not work: the results at “${path}” have no ID for the details address.`,
  "results-not-complete": ({ path }) =>
    `The result list did not work: the results at “${path}” are not complete. If they are IDs, enter a details address.`,
  "title-not-there": ({ field, names }) =>
    `The fields did not work: no result has a title at “${field}”.${itHas(names)}`,
  "limits-unknown":
    "Artwall does not know this source’s limit, so it starts carefully.",
  "limits-of-wikidata":
    "Wikidata allows 200 a minute when Artwall says who it is.",
  "limits-of-wikipedia":
    "Wikipedia shares the limit of Wikidata, 200 a minute for both together.",
  "limits-of-the-art-institute": "The Art Institute allows 60 a minute.",
  "limits-of-the-met": "The Met allows 80 a second.",
  "limits-of-cleveland":
    "The Cleveland Museum of Art tells no limit, so Artwall asks carefully.",
  "limits-of-the-rijksmuseum":
    "The Rijksmuseum tells no limit, so Artwall asks at most 4 times a second.",
  "limits-of-wikiart":
    "WikiArt allows 4 a second and 400 an hour with free keys.",
};
