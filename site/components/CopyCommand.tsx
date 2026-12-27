"use client";

import { useEffect, useState } from "react";

/** The commands are plain text without JavaScript; the button appears only when it can work. */
export function CopyCommand({ commands }: { commands: string[] }) {
  const [ready, setReady] = useState(false);
  const [status, setStatus] = useState<"" | "Copied" | "Copy failed. Select the text instead.">("");
  useEffect(() => setReady(true), []);

  async function copy() {
    try {
      await navigator.clipboard.writeText(commands.join("\n"));
      setStatus("Copied");
    } catch {
      setStatus("Copy failed. Select the text instead.");
    }
    setTimeout(() => setStatus(""), 4000);
  }

  return (
    <div className="border-2 border-board-accent">
      <pre className="whitespace-pre-wrap break-words p-3 text-[0.82rem] leading-8 sm:p-6 sm:text-base">
        <code>{commands.join("\n")}</code>
      </pre>
      {ready && (
        <div className="flex flex-wrap items-center gap-4 border-t-2 border-board-accent p-3">
          <button
            type="button"
            onClick={copy}
            className="cursor-pointer bg-board-accent px-5 pt-1.5 pb-0.5 font-display text-xl font-semibold text-[#161513]"
          >
            Copy commands
          </button>
          <span role="status">{status}</span>
        </div>
      )}
    </div>
  );
}
