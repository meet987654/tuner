import { results } from "@/lib/results";
import type { Condition, HinglishSystem, TypeKey } from "@/lib/types";

const { types, total, systems } = results.hinglish;

const TYPE_NAME: Record<TypeKey, string> = { amounts: "amounts", phones: "phones", pins: "PINs", ids: "IDs" };
const CONDITIONS: { key: Condition; label: string }[] = [
  { key: "clean", label: "Clean audio" },
  { key: "phone", label: "Phone audio" },
];

const groupLabel = (key: TypeKey, count: number) => `${count} ${TYPE_NAME[key]}`;

/** Most exact first; ties by readable. */
const ranked = (condition: Condition) =>
  [...systems].sort((a, b) => {
    const x = a.results[condition].main;
    const y = b.results[condition].main;
    return y.strict.hits - x.strict.hits || y.judged.hits - x.judged.hits;
  });

/** Built from the numbers, so it can't drift from them. */
function summary(condition: Condition): string {
  const [first, second] = ranked(condition);
  const pair = results.hinglish.pairs[condition].find((p) => p.a === first.id && p.b === second.id);
  const a = first.results[condition].main.strict.hits;
  const b = second.results[condition].main.strict.hits;
  const gap = pair?.differences.strict.clear ? "That gap is clear." : "There is no clear gap between them.";
  return `${first.label} wrote ${a} of ${total} exactly and ${second.label} wrote ${b}. ${gap}`;
}

function Squares({ system, condition }: { system: HinglishSystem; condition: Condition }) {
  return (
    <div className="row-squares" aria-hidden="true">
      {types.map(({ key }) => {
        const scores = system.results[condition].byType[key];
        const exact = scores.strict.hits;
        const readable = scores.judged.hits - exact;
        const wrong = scores.strict.total - scores.judged.hits;
        const kinds = [
          ...Array(exact).fill("exact"),
          ...Array(readable).fill("readable"),
          ...Array(wrong).fill("wrong"),
        ];
        return (
          <div className="group" key={key} data-type={key}>
            {kinds.map((kind, i) => (
              <span key={i} className={`sq sq-${kind}`} />
            ))}
          </div>
        );
      })}
    </div>
  );
}

function Key() {
  const items = [
    ["exact", "Exact"],
    ["readable", "Misspelled but readable"],
    ["wrong", "Wrong"],
  ];
  return (
    <ul className="flex flex-wrap gap-x-6 gap-y-1 [--sq:16px]">
      {items.map(([kind, label]) => (
        <li key={kind} className="flex items-center gap-2">
          <span aria-hidden="true" className={`sq sq-${kind}`} />
          {label}
        </li>
      ))}
    </ul>
  );
}

function CountTable({ condition, label }: { condition: Condition; label: string }) {
  return (
    <div data-condition={condition} className="overflow-x-auto" tabIndex={0} role="region" aria-label={`${label}: counts`}>
      <table className="w-full min-w-[36rem] border-collapse text-left text-base">
        <caption className="py-2 text-left font-semibold">
          {label}: exact / readable (exact plus misspelled), out of each type&apos;s count
        </caption>
        <thead>
          <tr className="border-b-2 border-rule">
            <th scope="col" className="py-2 pr-4">System</th>
            {types.map(({ key, count }) => (
              <th scope="col" className="py-2 pr-4" key={key}>{groupLabel(key, count)}</th>
            ))}
            <th scope="col" className="py-2">All {total}</th>
          </tr>
        </thead>
        <tbody>
          {systems.map((s) => (
            <tr key={s.id} className="border-b border-hair">
              <th scope="row" className="py-2 pr-4 font-medium">{s.label}</th>
              {types.map(({ key }) => (
                <td className="py-2 pr-4 tabular-nums" key={key}>
                  {s.results[condition].byType[key].strict.hits} / {s.results[condition].byType[key].judged.hits}
                </td>
              ))}
              <td className="py-2 tabular-nums">
                {s.results[condition].main.strict.hits} / {s.results[condition].main.judged.hits}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ScoreChart() {
  return (
    <div className="chart">
      <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-2">
        <h2 id="chart-title" className="text-[clamp(1.75rem,3.5vw,2.5rem)]">
          {systems.length} systems, {total} numbers each
        </h2>
        <fieldset>
          <legend className="sr-only">Audio condition</legend>
          <div className="switch">
            {CONDITIONS.map(({ key, label }) => (
              <label key={key}>
                <input type="radio" name="condition" id={`cond-${key}`} defaultChecked={key === "clean"} />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
      </div>
      {CONDITIONS.map(({ key: condition }) => (
        <p key={condition} data-condition={condition} className="mt-2 font-semibold">
          {summary(condition)}
        </p>
      ))}
      <div className="mt-2 flex flex-wrap justify-between gap-x-8 gap-y-1 text-base">
        <p className="text-muted">
          One speaker, 60 scripted lines. Phone audio is simulated. Includes{" "}
          <a href="https://elevenlabs.io">elevenlabs.io</a> results.
        </p>
        <Key />
      </div>

      {CONDITIONS.map(({ key: condition, label }) => (
        <div key={condition} data-condition={condition}>
          <div className="chart-head mt-3 border-b-[3px] border-rule pb-1 font-semibold" aria-hidden="true">
            <span>System</span>
            <div className="row-squares">
              {types.map(({ key, count }) => (
                <div key={key} style={{ width: `calc(${count} * var(--sq) + ${(count - 1) * 2}px)` }}>
                  <span className="group-name whitespace-nowrap">{groupLabel(key, count)}</span>
                </div>
              ))}
            </div>
            <span className="row-score text-right">Exact</span>
          </div>
          <p className="mt-3 text-base text-muted @min-[52rem]:hidden">
            Each system&apos;s squares: {types.map((t) => groupLabel(t.key, t.count)).join(", ")}, in that order.
          </p>
          <ol aria-label={`${label} scores`} className="mt-1">
            {ranked(condition).map((system) => {
              const { strict, judged } = system.results[condition].main;
              return (
                <li key={system.id} data-system={system.id} className="row border-b border-hair py-2">
                  <span className="self-center font-semibold leading-tight">
                    {system.label}
                    <span className="block text-sm font-normal text-muted">
                      {system.hosting === "hosted" ? "Hosted API" : "Open model"}
                    </span>
                  </span>
                  <Squares system={system} condition={condition} />
                  <p className="row-score flex flex-col items-end leading-none @min-[52rem]:flex-row-reverse @min-[52rem]:items-baseline @min-[52rem]:justify-start @min-[52rem]:gap-3">
                    <span className="font-display text-4xl font-bold tabular-nums @min-[52rem]:text-3xl">
                      {strict.hits}
                      <span className="text-xl font-semibold text-muted">/{strict.total}</span>
                    </span>
                    <span className="block text-sm text-muted">
                      <span className="sr-only">exact, </span>
                      {judged.hits} readable
                    </span>
                  </p>
                </li>
              );
            })}
          </ol>
        </div>
      ))}

      <p className="mt-4 max-w-3xl text-base text-muted">
        Rows are ordered by exact count. “Exact” is the automatic score, fixed before the first run;
        digits and number words both count. Squares show counts, not specific lines: the first square in one row is not the same number as
        the first square in another. “Readable” counts exact answers plus misspelled ones that the
        author judged a reader would still get right. That judging was not blind.
      </p>
      <details className="mt-4">
        <summary className="cursor-pointer font-semibold underline">The chart as a table</summary>
        {CONDITIONS.map(({ key, label }) => (
          <CountTable key={key} condition={key} label={label} />
        ))}
      </details>
    </div>
  );
}
