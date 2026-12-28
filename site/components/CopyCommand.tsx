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
    <div className="overflow-hidden rounded-2xl bg-shade">
      <pre className="whitespace-pre-wrap break-words p-3 text-[0.82rem] leading-8 sm:p-6 sm:text-base">
        <code>{commands.join("\n")}</code>
      </pre>
      {ready && (
        <div className="flex flex-wrap items-center gap-4 border-t border-hair p-3">
          <button
            type="button"
            onClick={copy}
            className="btn btn-solid"
          >
            Copy commands
          </button>
          <span role="status">{status}</span>
        </div>
      )}
    </div>
  );
}
