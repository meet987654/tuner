import wrong from "@/content/wrong-amounts.json";
import { results } from "@/lib/results";

const rupees = (n: number) => `₹${n.toLocaleString("en-IN")}`;
const model = results.hinglish.systems.find((s) => s.id === wrong.system)!.label;

// Drawn, not recorded: the site ships no audio. The red stretch stands for the number.
const BARS = Array.from({ length: 56 }, (_, i) => ({
  height: Math.round(14 + 82 * Math.abs(Math.sin(i * 0.55) * Math.sin(i * 0.17 + 0.6))),
  miss: i >= 24 && i < 38,
}));

export function HeardDemo() {
  return (
    <section aria-labelledby="cost-title" className="demo panel p-5 md:p-8">
      <h2 id="cost-title" className="text-xl">What a wrong number costs</h2>
      <fieldset className="mt-4">
        <legend className="sr-only">Example amount</legend>
        <div className="switch">
          {wrong.examples.map(({ said }, i) => (
            <label key={said}>
              <input type="radio" name="example" id={`ex-${i}`} defaultChecked={i === 0} />
              {rupees(said)}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="wave mt-6" aria-hidden="true">
        {BARS.map((bar, i) => (
          <span key={i} className={bar.miss ? "miss" : undefined} style={{ height: `${bar.height}%` }} />
        ))}
      </div>
      {wrong.examples.map(({ said, written }, i) => (
        <div key={said} data-ex={i}>
        <dl className="mt-6 grid grid-cols-2 gap-4 border-t border-hair pt-5">
          <div>
            <dt className="text-sm text-muted">Said</dt>
            <dd className="text-4xl font-semibold tabular-nums md:text-5xl">{rupees(said)}</dd>
          </div>
          <div>
            <dt className="text-sm text-muted">Written as</dt>
            <dd className="text-4xl font-semibold tabular-nums text-wrong md:text-5xl">{rupees(written)}</dd>
          </div>
        </dl>
        </div>
      ))}
      <p className="mt-4 text-sm text-muted">
        Written by {model} from the clean test recordings. The waveform is a drawing, not the recording.
      </p>
    </section>
  );
}
