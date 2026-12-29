// Prints every message of the browser in English and in one other language, as JSON.
//
//   node scripts/translations/messages.mjs nl
//
// It finds the messages by itself: every en.ts with the file of the other language
// beside it. A message with values comes once for each form that its values need.

// Times read the same on every computer. Before anything makes a date.
process.env.TZ = "UTC";

import { globSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { frontend, installed, withFrontend } from "../frontend-modules.mjs";
import { Comments } from "./comments.mjs";
import { differentForms } from "./forms.mjs";
import { Samples } from "./samples.mjs";

const root = dirname(dirname(dirname(fileURLToPath(import.meta.url))));
const codesFile = join(root, "backend/src/artwall/core/codes.json");
const ts = installed("typescript");

const CODES = "lib/language/codes";
/** A plural rule can depend on numbers up to here. */
const HIGHEST_COUNT = 200;

const isObject = (value) => value !== null && typeof value === "object";

/** What somebody reads of a message: of a heading with more below it each on a line,
 * and of a link its words. */
function textOf(said) {
  if (typeof said === "string" || typeof said === "number") {
    return `${said}`;
  }
  if (!isObject(said)) {
    return "";
  }
  if ("$$typeof" in said) {
    return textInside(said.props.children);
  }
  const { sentence, ...parts } = said;
  const lines = Object.values(parts).map(textOf);
  const usual = [`${said.title}.`, `${said.title}. ${said.advice}`];
  return [...lines, usual.includes(sentence) ? "" : textOf(sentence)]
    .filter(Boolean)
    .join("\n");
}

const textInside = (children) =>
  Array.isArray(children) ? children.map(textOf).join("") : textOf(children);

/** One number at least for each form that the languages have. */
function countsFor(languages) {
  const counts = new Set([1, 0, 2]);
  for (const language of languages) {
    const rules = new Intl.PluralRules(language);
    const forms = new Map();
    for (let count = 0; count <= HIGHEST_COUNT; count += 1) {
      const form = rules.select(count);
      forms.set(form, forms.get(form) ?? count);
    }
    forms.forEach((count) => counts.add(count));
  }
  return [...counts];
}

/** What a page would put in a message, in the language of these shared messages. */
const wordsFrom = ({ codeWords, wordsWithTitle }, shared) => ({
  areLeftOut: false,
  shared,
  code: (told) => codeWords(told, shared.codes),
  titled: (code) => wordsWithTitle({ code, values: {} }, shared.codes),
});

class Reader {
  constructor(checker, comments, samples, words) {
    this.checker = checker;
    this.comments = comments;
    this.samples = samples;
    this.words = words;
    this.messages = [];
    /** Objects that have their rows already, or get them where they are exported. */
    this.elsewhere = new Map();
  }

  /** Each part of the messages that has a file of its own is read there. */
  leaveOut(place, values) {
    if (values.every(isObject) && !this.elsewhere.has(values[0])) {
      this.elsewhere.set(values[0], { place, other: values[1] });
    }
  }

  isElsewhere(place, values) {
    const found = this.elsewhere.get(values[0]);
    return (
      found !== undefined && found.other === values[1] && found.place !== place
    );
  }

  /** @param values the same message, or messages, in both languages */
  read(place, path, values, type, about) {
    const [english] = values;
    const where = `${place}: ${path.join(".")}`;
    if (typeof english === "function") {
      this.readFunction(where, values, type, about);
    } else if (!isObject(english) || "sentence" in english) {
      this.add(where, "", values.map(textOf), about);
    } else if (!this.isElsewhere(where, values)) {
      this.leaveOut(where, values);
      this.readParts(place, path, values, type, about);
    }
  }

  readParts(place, path, values, type, about) {
    const names = new Set(values.flatMap((value) => Object.keys(value ?? {})));
    for (const name of names) {
      const symbol = type && this.checker.getPropertyOfType(type, name);
      const own = symbol && this.comments.of(symbol);
      this.read(
        place,
        [...path, name],
        values.map((value) => value?.[name]),
        symbol
          ? this.checker.getTypeOfSymbol(symbol)
          : type && this.checker.getIndexTypeOfType(type, ts.IndexKind.String),
        own || about,
      );
    }
  }

  readFunction(where, values, type, about) {
    const [signature] = type?.getCallSignatures() ?? [];
    this.addForms(
      where,
      this.samples.ofArguments(where, signature?.parameters ?? []),
      (at, given) => textOf(values[at](...given)),
      values,
      about,
    );
  }

  /** The codes of the server have examples of their own. */
  readCodes(codes, commentOf) {
    for (const [group, ofGroup] of Object.entries(codes)) {
      for (const [code, example] of Object.entries(ofGroup)) {
        const where = `${CODES}: ${group}.${code}`;
        const about = commentOf(group, code) || "What the server tells.";
        const messages = this.words.map(({ shared }) => shared.codes[group][code]);
        if (typeof messages[0] !== "function") {
          this.add(where, "", messages.map(textOf), about);
          continue;
        }
        this.addForms(
          where,
          this.samples.ofCode(where, example),
          (at, values) => textOf(messages[at](values)),
          messages,
          about,
        );
      }
    }
  }

  addForms(where, samples, say, messages, about) {
    const said = samples.flatMap(({ make, cost, how }) => {
      const form = how.join(", ");
      try {
        const inAll = (more) =>
          this.words.map((words, at) => say(at, make({ ...words, ...more })));
        // Without words that other messages have, the texts tell whether this message
        // itself changed.
        const own = inAll({ areLeftOut: true });
        return [{ cost, how: form, texts: inAll({}), own }];
      } catch (error) {
        // The others are there still, and whoever asked hears of this one.
        console.error(`Left out ${where} (${form || "its usual form"}): ${error}`);
        return [];
      }
    });
    const forms = differentForms(said);
    // Without any example, its source still tells what it says.
    const rows =
      forms.length > 0 ? forms : [{ how: "", texts: messages.map(String) }];
    for (const { how, texts, own } of rows) {
      this.add(where, how, texts, about, own);
    }
  }

  add(where, form, [english, translation], about, own = [english, translation]) {
    this.messages.push({ where, form, english, translation, own, about: about ?? "" });
  }
}

/** Every pair of files with messages, by the folder that they are in. */
function filesWithMessages(language) {
  const found = [];
  for (const file of globSync("src/**/en.{ts,tsx}", { cwd: frontend }).sort()) {
    const beside = globSync(join(dirname(file), `${language}.{ts,tsx}`), {
      cwd: frontend,
    });
    if (beside.length !== 1) {
      throw new Error(`There is no ${language}.ts beside frontend/${file}.`);
    }
    found.push({ place: dirname(file).slice("src/".length), file, other: beside[0] });
  }
  return found;
}

function checkerOf(files) {
  const config = ts.readConfigFile(join(frontend, "tsconfig.json"), ts.sys.readFile);
  const { options } = ts.parseJsonConfigFileContent(config.config, ts.sys, frontend);
  const program = ts.createProgram(
    files.map((file) => join(frontend, file)),
    options,
  );
  const checker = program.getTypeChecker();
  const exportsOf = (file) =>
    checker.getExportsOfModule(
      checker.getSymbolAtLocation(program.getSourceFile(join(frontend, file))),
    );
  return { checker, exportsOf };
}

async function readAll(language, load) {
  const files = filesWithMessages(language);
  const codes = JSON.parse(readFileSync(codesFile, "utf8"));
  const { checker, exportsOf } = checkerOf(files.map(({ file }) => file));
  const { sharedMessages } = await load("/src/lib/language/messages.ts");
  const list = await load(`/src/${CODES}/list.ts`);
  const words = ["en", language].map((one) => wordsFrom(list, sharedMessages[one]));
  const comments = new Comments(ts, checker);
  const samples = new Samples(ts, checker, countsFor(["en", language]));
  const reader = new Reader(checker, comments, samples, words);

  const exported = [];
  for (const { place, file, other } of files) {
    // The codes are read by their list, which names the group of each.
    const isOfCodes = `${place}/`.startsWith(`${CODES}/`);
    const [english, translated] = [await load(`/${file}`), await load(`/${other}`)];
    for (const symbol of exportsOf(file)) {
      const { name } = symbol;
      const inOther = name === "en" ? language : name;
      if (!(name in english) || !(inOther in translated)) {
        continue; // A type, or something that only English needs.
      }
      const values = [english[name], translated[inOther]];
      // Named as components find it: without the name of the whole.
      const path = name === "en" ? [] : [name];
      reader.leaveOut(`${place}: ${path.join(".")}`, values);
      if (!isOfCodes) {
        exported.push({ place, path, values, symbol });
      }
    }
  }
  for (const { place, path, values, symbol } of exported) {
    reader.read(place, path, values, checker.getTypeOfSymbol(symbol), "");
  }
  const [codeWords] = exportsOf(`src/${CODES}/en.ts`).filter(
    ({ name }) => name === "codes",
  );
  reader.readCodes(codes, comments.insideOf(codeWords));
  return reader.messages;
}

const [language] = process.argv.slice(2);
const answer = await withFrontend(async (load) => {
  const { sharedMessages } = await load("/src/lib/language/messages.ts");
  const languages = Object.keys(sharedMessages);
  const messages = languages.includes(language) ? await readAll(language, load) : [];
  return { languages, messages };
});
console.log(JSON.stringify(answer));
