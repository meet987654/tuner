/**
 * Reads runs/hinglish-summary/SUMMARY.md and docs/results.md and writes
 * generated/results.json. Every score on the site comes from here.
 * Stops with an error if a table is missing or the numbers don't add up.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import type {
  Condition,
  ConditionResult,
  Difference,
  HinglishSystem,
  Mode,
  ModeScores,
  Pair,
  Results,
  Score,
  TypeKey,
} from "../lib/types.ts";

const ROOT = new URL("../../", import.meta.url);
const read = (path: string) => readFileSync(new URL(path, ROOT), "utf8").replace(/\r\n/g, "\n");

const MODES: Mode[] = ["strict", "soundAlike", "judged"];
const MODE_LABEL: Record<string, Mode> = {
  STRICT: "strict",
  "SOUND-ALIKE": "soundAlike",
  "HUMAN-JUDGED*": "judged",
};
const TYPES: TypeKey[] = ["amounts", "phones", "pins", "ids"];

/** Display names. `version` is matched against the Settings table of SUMMARY.md. */
const SYSTEMS: Record<string, Pick<HinglishSystem, "id" | "label" | "hosting"> & { version: string }> = {
  "ElevenLabs scribe_v3": { id: "elevenlabs", label: "ElevenLabs Scribe v3", hosting: "hosted", version: "elevenlabs-scribe_v3" },
  Sarvam: { id: "sarvam", label: "Sarvam saaras:v4", hosting: "hosted", version: "sarvam-saaras-v4" },
  RNNT: { id: "rnnt", label: "IndicConformer RNNT", hosting: "open", version: "indicconformer-rnnt" },
  CTC: { id: "ctc", label: "IndicConformer CTC", hosting: "open", version: "indicconformer-ctc" },
  Medium: { id: "medium", label: "Whisper medium", hosting: "open", version: "whisper-medium" },
  "Cartesia ink-whisper": { id: "cartesia", label: "Cartesia ink-whisper", hosting: "hosted", version: "cartesia-ink-whisper" },
  Turbo: { id: "turbo", label: "Whisper large-v3-turbo", hosting: "open", version: "whisper-large-v3-turbo" },
};

function fail(message: string): never {
  throw new Error(`build-data: ${message}`);
}

/** Text of the section whose "## " heading starts with `heading`. */
function section(markdown: string, heading: string): string {
  const parts = markdown.split(/^## /m).filter((p) => p.startsWith(heading));
  const exact = parts.find((p) => p.split("\n")[0] === heading);
  const found = exact ?? (parts.length === 1 ? parts[0] : undefined);
  return found ?? fail(`section "## ${heading}" not found exactly once`);
}

/** Rows of the first table in `text`, without the header and divider rows. */
function table(text: string, name: string): string[][] {
  const lines = text.split("\n");
  const start = lines.findIndex((l) => l.startsWith("|"));
  if (start < 0) fail(`no table in "${name}"`);
  const rows: string[][] = [];
  for (let i = start; i < lines.length && lines[i].startsWith("|"); i++) {
    rows.push(lines[i].split("|").slice(1, -1).map((c) => c.trim()));
  }
  return rows.slice(2);
}

function num(text: string): number {
  const value = Number(text.replace("−", "-").replace("+", ""));
  if (text.trim() === "" || Number.isNaN(value)) fail(`not a number: "${text}"`);
  return value;
}

function match(text: string, pattern: RegExp): string[] {
  return pattern.exec(text)?.slice(1) ?? fail(`cannot read "${text}"`);
}

/** "41/42 = 97.6 (87.7–99.6)" */
function score(cell: string): Score {
  const [hits, total, pct, low, high] = match(
    cell,
    /^(\d+)\/(\d+) = ([\d.]+) \(([\d.]+)–([\d.]+)\)$/,
  ).map(num);
  return { hits, total, pct, low, high };
}

function system(name: string): string {
  if (!SYSTEMS[name]) fail(`unknown system "${name}": add it to SYSTEMS`);
  return SYSTEMS[name].id;
}

function hinglishCondition(summary: string, condition: Condition): Map<string, ConditionResult> {
  const out = new Map<string, ConditionResult>();
  for (const [name, ...cells] of table(section(summary, `Main score, ${condition}`), "main score")) {
    system(name);
    const main = Object.fromEntries(MODES.map((m, i) => [m, score(cells[i])])) as ModeScores;
    out.set(name, { main, byType: {} as ConditionResult["byType"] });
  }
  for (const [name, mode, ...cells] of table(
    section(summary, `By type with 95% CI, ${condition}`),
    "by type",
  )) {
    const entry = out.get(name) ?? fail(`"${name}" is in by-type but not in the main table`);
    TYPES.forEach((type, i) => {
      entry.byType[type] ??= {} as ModeScores;
      entry.byType[type][MODE_LABEL[mode] ?? fail(`unknown mode "${mode}"`)] = score(cells[i]);
    });
  }
  // The count-only "by type" table must agree with the table that has intervals.
  for (const [name, ...cells] of table(section(summary, `By type, ${condition}`), "counts")) {
    const entry = out.get(name) ?? fail(`"${name}" is in by-type counts only`);
    TYPES.forEach((type, i) => {
      const counts = match(cells[i], /^(\d+) \/ (\d+) \/ (\d+) of (\d+)$/).map(num);
      const expected = [...MODES.map((m) => entry.byType[type][m].hits), entry.byType[type].strict.total];
      if (counts.join() !== expected.join()) fail(`by-type tables disagree: ${name} ${type}`);
    });
  }
  for (const [name, entry] of out) {
    for (const mode of MODES) {
      const sum = TYPES.reduce((s, t) => s + entry.byType[t][mode].hits, 0);
      const total = TYPES.reduce((s, t) => s + entry.byType[t][mode].total, 0);
      if (sum !== entry.main[mode].hits || total !== entry.main[mode].total) {
        fail(`${name} ${condition} ${mode}: types add to ${sum}/${total}`);
      }
    }
    for (const type of TYPES) {
      if (entry.byType[type].judged.hits < entry.byType[type].strict.hits) {
        fail(`${name} ${condition} ${type}: judged is below strict`);
      }
    }
  }
  return out;
}

function pairs(summary: string, condition: Condition): Pair[] {
  const rows = table(section(summary, `Paired differences between systems, ${condition}`), "pairs");
  return rows.map(([names, ...cells]) => {
    const [a, b] = names.split(" − ");
    const differences = Object.fromEntries(
      MODES.map((m, i) => {
        const [points, low, high, mark] = match(
          cells[i],
          /^([+-][\d.]+) \(([+-][\d.]+) to ([+-][\d.]+)\)( ✔)?$/,
        );
        const d: Difference = { points: num(points), low: num(low), high: num(high), clear: !!mark };
        return [m, d];
      }),
    ) as Pair["differences"];
    return { a: system(a), b: system(b), differences };
  });
}

/** "7.1 (6.0–8.3)" */
function interval(cell: string): [number, number, number] {
  return match(cell, /^([\d.]+) \(([\d.]+)–([\d.]+)\)$/).map(num) as [number, number, number];
}

export function build(summary: string, results: string): Results {
  const versions = new Map(
    table(section(summary, "Settings"), "versions").map(([k, v]) => [k, v]),
  );
  const clean = hinglishCondition(summary, "clean");
  const phone = hinglishCondition(summary, "phone");
  if (clean.size !== phone.size) fail("clean and phone list different systems");

  const systems: HinglishSystem[] = [...clean].map(([name, result]) => {
    const info = SYSTEMS[name];
    return {
      id: info.id,
      source: name,
      label: info.label,
      hosting: info.hosting,
      version: versions.get(info.version) ?? fail(`no version for ${name}`),
      results: { clean: result, phone: phone.get(name) ?? fail(`no phone row for ${name}`) },
    };
  });

  const first = systems[0].results.clean;
  const types = TYPES.map((key) => ({ key, count: first.byType[key].strict.total }));

  const demo = table(section(results, "Kathbath Hindi demo set"), "Hindi table").map((c) => {
    const [werNorm, low, high] = interval(c[3]);
    return { system: c[1], language: c[2].replaceAll("`", ""), werNorm, low, high, cerNorm: num(c[4]), werRaw: num(c[6]), latency: c[7] };
  });
  const g711 = table(section(results, "Telephony with the G.711"), "G.711 table").map((c) => {
    const [werNorm, low, high] = interval(c[1]);
    return { system: c[0], werNorm, low, high, cerNorm: num(c[2]) };
  });
  if (demo.length < 2 || g711.length < 2) fail("Hindi tables look empty");

  return {
    hinglish: {
      types,
      total: first.main.strict.total,
      systems,
      pairs: { clean: pairs(summary, "clean"), phone: pairs(summary, "phone") },
    },
    hindi: { clean: demo, g711 },
  };
}

const data = build(read("runs/hinglish-summary/SUMMARY.md"), read("docs/results.md"));
mkdirSync(new URL("../generated/", import.meta.url), { recursive: true });
writeFileSync(new URL("../generated/results.json", import.meta.url), JSON.stringify(data, null, 2) + "\n");
console.log(`build-data: ${data.hinglish.systems.length} Hinglish systems, ${data.hindi.clean.length} Hindi rows`);
