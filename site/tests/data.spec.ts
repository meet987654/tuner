/**
 * Fails if the site and the source files disagree. It reads SUMMARY.md with its own
 * few lines of parsing, so a bug in scripts/build-data.ts can't hide itself.
 */
import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";

const summary = readFileSync(new URL("../../runs/hinglish-summary/SUMMARY.md", import.meta.url), "utf8").replace(/\r/g, "");

/** hits per type from "## By type, <condition>": "12 / 12 / 15 of 15" */
function counts(condition: "clean" | "phone") {
  const body = summary.split(`\n## By type, ${condition} (`)[1].split("\n## ")[0];
  return body
    .split("\n")
    .filter((line) => line.startsWith("|"))
    .slice(2)
    .map((line) => {
      const [name, ...cells] = line.split("|").slice(1, -1).map((c) => c.trim());
      return {
        name,
        types: cells.map((c) => {
          const [strict, , judged, total] = c.match(/\d+/g)!.map(Number);
          return { exact: strict, readable: judged - strict, wrong: total - judged };
        }),
      };
    });
}

const IDS: Record<string, string> = {
  "ElevenLabs scribe_v3": "elevenlabs",
  Sarvam: "sarvam",
  RNNT: "rnnt",
  CTC: "ctc",
  Medium: "medium",
  "Cartesia ink-whisper": "cartesia",
  Turbo: "turbo",
};

for (const condition of ["clean", "phone"] as const) {
  test(`${condition}: every square matches SUMMARY.md`, async ({ page }) => {
    await page.goto("/");
    const actual = await page.locator(`[data-condition="${condition}"] li[data-system]`).evaluateAll((rows) =>
      rows.map((row) => ({
        id: row.getAttribute("data-system"),
        types: [...row.querySelectorAll("[data-type]")].map((group) => ({
          type: group.getAttribute("data-type"),
          exact: group.querySelectorAll(".sq-exact").length,
          readable: group.querySelectorAll(".sq-readable").length,
          wrong: group.querySelectorAll(".sq-wrong").length,
        })),
        score: row.querySelector(".row-score")!.textContent,
      })),
    );
    const hits = (row: ReturnType<typeof counts>[number]) => ({
      exact: row.types.reduce((s, t) => s + t.exact, 0),
      readable: row.types.reduce((s, t) => s + t.exact + t.readable, 0),
    });
    const ranked = counts(condition).sort((a, b) => hits(b).exact - hits(a).exact || hits(b).readable - hits(a).readable);
    const expected = ranked.map(({ name, types }) => {
      const exact = types.reduce((s, t) => s + t.exact, 0);
      const readable = types.reduce((s, t) => s + t.exact + t.readable, 0);
      return {
        id: IDS[name],
        types: ["amounts", "phones", "pins", "ids"].map((type, i) => ({ type, ...types[i] })),
        score: `${exact}/42exact, ${readable} readable`,
      };
    });
    expect(expected).toHaveLength(Object.keys(IDS).length);
    expect(actual).toEqual(expected);
  });
}
