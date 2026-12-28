import Link from "next/link";
import { CopyCommand } from "@/components/CopyCommand";
import { HeardDemo } from "@/components/HeardDemo";
import { ScoreChart, summary } from "@/components/ScoreChart";
import { REPO_URL } from "@/site.config";

export const metadata = { alternates: { canonical: "/" } };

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
      <section className="wrap grid items-center gap-10 pt-10 pb-12 md:pt-16 md:pb-16 lg:grid-cols-[6fr_5fr]">
        <div>
          <h1 className="text-[clamp(2.25rem,5.4vw,4.25rem)]">
            Know which <span className="whitespace-nowrap">speech-to-text</span> gets Indian numbers right.
          </h1>
          <p className="mt-5 max-w-xl text-lg text-muted">
            Tuner is an open-source tool that tests speech-to-text on Hinglish calls: amounts, phone numbers,
            PINs and IDs.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <Link href="/results/" className="btn btn-solid">
              See the results
            </Link>
            <a href={REPO_URL} className="btn">
              View on GitHub
            </a>
          </div>
          <p className="mt-7 max-w-xl border-l-2 border-solid pl-4 text-base">
            <a href="#chart-title">On clean audio</a>: {summary("clean")}
          </p>
        </div>
        <HeardDemo />
      </section>

      <section aria-labelledby="chart-title" className="wrap pb-16 md:pb-24">
        <div className="panel p-4 md:p-8">
          <ScoreChart />
        </div>
      </section>

      <section aria-labelledby="does-title" className="wrap pb-16 md:pb-24">
        <h2 id="does-title" className="h-section">What Tuner does</h2>
        <div className="mt-8 border-t border-hair">
          {PARTS.map((part) => (
            <div key={part.command} className="grid gap-x-12 gap-y-3 border-b border-hair py-8 lg:grid-cols-[2fr_3fr]">
              <div>
                <h3 className="text-2xl">{part.name}</h3>
                <p className="mt-3">
                  <code className="rounded-full bg-shade px-3 py-1">{part.command}</code>
                </p>
              </div>
              <p className="max-w-2xl text-muted">{part.text}</p>
            </div>
          ))}
        </div>
        <p className="mt-6 max-w-2xl text-muted">
          Fine-tuning a small open model on your own data is planned. It is not built yet.
        </p>
      </section>

      <section aria-labelledby="install-title" className="wrap pb-16 md:pb-24">
        <div className="panel grid gap-x-12 gap-y-8 p-6 md:p-10 lg:grid-cols-[2fr_3fr]">
          <div>
            <h2 id="install-title" className="h-section">Install it</h2>
            <p className="mt-4 max-w-md text-muted">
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
