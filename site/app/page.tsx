import Link from "next/link";
import { CopyCommand } from "@/components/CopyCommand";
import { ScoreChart } from "@/components/ScoreChart";
import wrong from "@/content/wrong-amounts.json";
import { results } from "@/lib/results";
import { REPO_URL } from "@/site.config";

export const metadata = { alternates: { canonical: "/" } };

const rupees = (n: number) => `₹${n.toLocaleString("en-IN")}`;
const model = results.hinglish.systems.find((s) => s.id === wrong.system)!.label;

const INSTALL = [
  "git clone https://github.com/meet987654/tuner.git",
  "cd tuner",
  'pip install -e ".[dev]"',
  "tuner --help",
];

const PARTS = [
  {
    name: "Benchmark",
    command: "tuner bench",
    text: "Run hosted speech-to-text APIs and open models on the same recordings. Tuner checks every amount, phone number, PIN and ID, and shows 95% intervals so you can see which gaps are real.",
  },
  {
    name: "Correct your own test set",
    command: "tuner gold serve",
    text: "Cut your calls into short clips, fix each transcript and tag the numbers in a page that runs on your own machine. Those corrected lines are what every system is scored against.",
  },
  {
    name: "Compare a new vendor beside your live one",
    command: "tuner shadow serve",
    text: "A small proxy returns your current vendor’s answer to the caller and sends the same audio to the new one in the background. It logs both so you can see where they differ.",
  },
];

export default function Home() {
  return (
    <>
      <section className="border-b-[6px] border-rule bg-sign text-sign-ink">
        <div className="wrap py-5 md:py-7">
          <h1 className="max-w-[20em] text-[clamp(2.25rem,5vw,3.9rem)] leading-none">
            Know which <span className="whitespace-nowrap">speech-to-text</span> gets Indian numbers right.
          </h1>
          <div className="mt-3 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between lg:gap-10">
            <p className="max-w-2xl md:text-lg">
              Tuner is an open-source tool that tests speech-to-text on Hinglish calls: amounts, phone
              numbers, PINs and IDs.
            </p>
            <div className="flex shrink-0 flex-wrap gap-3">
              <Link href="/results/" className="btn btn-solid">
                See the results
              </Link>
              <a href={REPO_URL} className="btn">
                View on GitHub
              </a>
            </div>
          </div>
        </div>
      </section>

      <section aria-labelledby="chart-title" className="wrap pt-4 pb-10 md:pb-14">
        <ScoreChart />
      </section>

      <section aria-labelledby="cost-title" className="border-y-[6px] border-rule bg-shade">
        <div className="wrap grid gap-x-12 gap-y-8 py-14 md:py-20 lg:grid-cols-[2fr_3fr]">
          <div>
            <h2 id="cost-title" className="h-section">What a wrong number costs</h2>
            <p className="mt-4 max-w-md">
              A voice agent acts on what it reads. These three amounts were written wrongly by{" "}
              <strong>{model}</strong> on the clean recordings.
            </p>
          </div>
          <table className="w-full border-collapse font-display font-bold">
            <caption className="sr-only">Amounts said and what {model} wrote</caption>
            <thead>
              <tr className="border-b-[3px] border-rule text-left text-2xl">
                <th scope="col" className="pb-1">Said</th>
                <th scope="col" className="pb-1 text-right">Written as</th>
              </tr>
            </thead>
            <tbody className="text-[clamp(2.75rem,9vw,5.5rem)] tabular-nums leading-none">
              {wrong.examples.map(({ said, written }) => (
                <tr key={said} className="border-b border-rule">
                  <td className="pt-5 pb-2">{rupees(said)}</td>
                  <td className="pt-5 pb-2 text-right text-wrong">{rupees(written)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="does-title" className="bg-sign text-sign-ink">
        <div className="wrap py-14 md:py-20">
          <h2 id="does-title" className="h-section">What Tuner does</h2>
          <div className="mt-8 border-t-[3px] border-current">
            {PARTS.map((part) => (
              <div key={part.command} className="grid gap-x-12 gap-y-2 border-b-[3px] border-current py-7 lg:grid-cols-[2fr_3fr]">
                <h3 className="text-3xl md:text-4xl">{part.name}</h3>
                <div>
                  <p className="max-w-2xl">{part.text}</p>
                  <p className="mt-2">
                    <code className="font-bold">{part.command}</code>
                  </p>
                </div>
              </div>
            ))}
          </div>
          <p className="mt-6 max-w-2xl">
            Fine-tuning a small open model on your own data is planned. It is not built yet.
          </p>
        </div>
      </section>

      <section aria-labelledby="install-title" className="bg-board text-board-ink">
        <div className="wrap grid gap-x-12 gap-y-8 py-14 md:py-20 lg:grid-cols-[2fr_3fr]">
          <div>
            <h2 id="install-title" className="h-section text-board-accent">Install it</h2>
            <p className="mt-4 max-w-md">
              You need Python 3.11 or newer and Git. The last line lists every command.{" "}
              <Link href="/docs/">Read the quick start.</Link>
            </p>
          </div>
          <div className="min-w-0">
            <CopyCommand commands={INSTALL} />
          </div>
        </div>
      </section>
    </>
  );
}
