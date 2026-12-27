/**
 * Checks content/wrong-amounts.json against the cached results on this machine.
 * Needs the private gold set and cache, so it runs locally, not in CI.
 * Prints amounts only.
 */
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";

const ROOT = new URL("../../", import.meta.url);
const claim = JSON.parse(readFileSync(new URL("../content/wrong-amounts.json", import.meta.url), "utf8"));
const gold = readFileSync(new URL("data/hinglish/gold/gold.jsonl", ROOT), "utf8")
  .split("\n")
  .filter(Boolean)
  .map((line) => JSON.parse(line));
const db = new DatabaseSync(new URL("data/cache/asr_cache.sqlite", ROOT), { readOnly: true });
const query = db.prepare("SELECT text FROM results WHERE system = ? AND audio_sha256 = ?");

let failed = false;
for (const { said, written } of claim.examples) {
  const found = gold.some((row) => {
    if (!row.tags.entities.some((e: { type: string; value: string }) => e.type === "amount" && e.value === String(said))) {
      return false;
    }
    const audio = readFileSync(new URL(`data/hinglish/gold/${row.audio_path}`, ROOT));
    const hit = query.get(claim.version, createHash("sha256").update(audio).digest("hex"));
    const numbers: string[] = String(hit?.text ?? "").replace(/(?<=\d),(?=\d)/g, "").match(/\d+/g) ?? [];
    return numbers.includes(String(written)) && !numbers.includes(String(said));
  });
  console.log(`${found ? "confirmed" : "NOT FOUND"}: ${said} written as ${written} by ${claim.version}`);
  failed ||= !found;
}
process.exit(failed ? 1 : 0);
