/**
 * Privacy check. Fails if private data is about to be committed or published.
 *
 *   node scripts/privacy-check.ts                 staged files (pre-commit hook)
 *   node scripts/privacy-check.ts --message FILE  a commit message (commit-msg hook)
 *   node scripts/privacy-check.ts --dir out       a built site (also used in CI)
 *   node scripts/privacy-check.ts --tracked       every tracked file under site/
 *
 * When the private gold set is on this machine, files are also compared with its
 * transcripts, phone numbers, PINs and IDs. Matches are reported by file, never printed.
 */
import { execFileSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(fileURLToPath(new URL("../../", import.meta.url)));
const git = (...args: string[]) =>
  execFileSync("git", args, { cwd: ROOT, encoding: "utf8", maxBuffer: 64 * 1024 * 1024 });

const BAD_PATHS: [RegExp, string][] = [
  [/(^|\/)data\//, "file under data/"],
  [/(^|\/)runs\/hinglish-numbers/, "private Hinglish run"],
  [/(^|\/)\.env(\.|$)/, "env file"],
  [/\.(wav|mp3|flac|m4a|ogg|opus|webm|sqlite|db)$/i, "audio or database file"],
  [/\.pdf$/i, "PDF"],
];

const BAD_TEXT: [RegExp, string][] = [
  [/\b(sk|rk)[-_][A-Za-z0-9_-]{20,}/, "API key"],
  [/\b(hf_|ghp_|gho_|AKIA|AIza)[A-Za-z0-9_-]{16,}/, "API key or token"],
  [/(api[_-]?key|secret|token)["']?\s*[:=]\s*["'][A-Za-z0-9_-]{16,}["']/i, "hard-coded secret"],
  [/(?<![\w.])(\+91[- ]?)?[6-9]\d{9}(?![\w.])/, "Indian phone number"],
];

/** Lock files are full of hashes, so number and text comparisons skip them. */
const SKIP_TEXT = /(^|\/)package-lock\.json$/;
const BINARY = /\.(png|jpe?g|ico|woff2?|ttf|otf|gz)$/i;

const squash = (s: string) => s.toLowerCase().replace(/[\s\-_.,"'।?!]+/g, "");

function privateStrings(): { texts: string[]; values: RegExp[] } {
  const gold = join(ROOT, "data/hinglish/gold/gold.jsonl");
  const texts: string[] = [];
  const values: RegExp[] = [];
  if (!existsSync(gold)) return { texts, values };
  for (const line of readFileSync(gold, "utf8").split("\n").filter(Boolean)) {
    const row = JSON.parse(line);
    // Any run of five words from a transcript.
    const words: string[] = row.reference_text.split(/\s+/);
    for (let i = 0; i + 5 <= words.length; i++) texts.push(squash(words.slice(i, i + 5).join("")));
    for (const e of row.tags.entities) {
      if (!["phone", "pin", "id"].includes(e.type)) continue;
      for (const value of [e.value, e.text]) {
        const key = squash(String(value ?? ""));
        if (key.length < 6) continue;
        const spaced = [...key].map((c) => c.replace(/[^\p{L}\p{N}]/u, "\\$&")).join("[\\s-]?");
        values.push(new RegExp(`(?<![\\p{L}\\p{N}])${spaced}(?![\\p{L}\\p{N}])`, "iu"));
      }
    }
  }
  return { texts, values };
}

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

const problems: string[] = [];

function checkText(where: string, text: string, secrets: ReturnType<typeof privateStrings>) {
  for (const [pattern, why] of BAD_TEXT) if (pattern.test(text)) problems.push(`${where}: ${why}`);
  if (secrets.values.some((v) => v.test(text))) problems.push(`${where}: private number or ID`);
  const flat = squash(text);
  if (secrets.texts.some((t) => flat.includes(t))) problems.push(`${where}: private transcript`);
}

const [mode, target] = process.argv.slice(2);
const secrets = privateStrings();

if (mode === "--message") {
  const message = readFileSync(target, "utf8");
  if (/co-authored-by|generated (with|by)/i.test(message)) {
    problems.push("commit message: attribution line");
  }
  checkText("commit message", message, secrets);
} else if (mode === "--dir") {
  for (const path of walk(resolve(target))) {
    for (const [pattern, why] of BAD_PATHS) {
      if (pattern.test(path.slice(ROOT.length).replaceAll("\\", "/"))) problems.push(`${path}: ${why}`);
    }
    // Minified bundles hold long numeric constants, so compare only readable output.
    if (/\.(html|txt|json|xml|svg)$/.test(path)) checkText(path, readFileSync(path, "utf8"), secrets);
  }
} else {
  const list =
    mode === "--tracked"
      ? git("ls-files", "-z", "site")
      : git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z");
  const files = list.split("\0").filter(Boolean);
  for (const file of files) {
    for (const [pattern, why] of BAD_PATHS) if (pattern.test(file)) problems.push(`${file}: ${why}`);
    if (SKIP_TEXT.test(file) || BINARY.test(file)) continue;
    const text = mode === "--tracked" ? readFileSync(join(ROOT, file), "utf8") : git("show", `:${file}`);
    checkText(file, text, secrets);
  }
}

if (problems.length) {
  console.error(`privacy check FAILED:\n  ${problems.join("\n  ")}`);
  process.exit(1);
}
const compared = secrets.texts.length ? "compared with the private gold set" : "patterns only";
console.log(`privacy check passed (${compared})`);
