import { AUTHOR, REPO_URL } from "@/site.config";

export function Footer() {
  return (
    <footer className="border-t border-hair text-base text-muted">
      <div className="wrap flex flex-col gap-3 py-10 md:flex-row md:flex-wrap md:justify-between">
        <p>
          <a href={`${REPO_URL}/blob/main/LICENSE`}>Apache-2.0 license</a>
          <span aria-hidden="true"> · </span>
          <a href={REPO_URL}>GitHub</a>
        </p>
        <p>
          Made by <a href={AUTHOR.url}>{AUTHOR.name}</a>
        </p>
        <p>
          Includes results from <a href="https://elevenlabs.io">elevenlabs.io</a>
        </p>
      </div>
    </footer>
  );
}
