import Link from "next/link";
import { REPO_URL } from "@/site.config";
import { Mark } from "./Mark";
import { MobileMenu } from "./MobileMenu";

const PAGES = [
  { href: "/results/", label: "Results" },
  { href: "/how-it-works/", label: "How it works" },
  { href: "/docs/", label: "Docs" },
];

export function Header() {
  const links = [
    ...PAGES.map((p) => (
      <Link key={p.href} href={p.href} className="block py-2 no-underline hover:underline">
        {p.label}
      </Link>
    )),
    <a key="github" href={REPO_URL} className="block py-2 no-underline hover:underline">
      GitHub
    </a>,
  ];
  return (
    <header className="bg-board text-board-ink">
      <a href="#main" className="sr-only-focus block p-3">
        Skip to content
      </a>
      <div className="wrap flex min-h-16 items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-2.5 font-display text-3xl font-bold text-board-accent no-underline">
          <Mark />
          <span className="pt-1">Tuner</span>
        </Link>
        <nav aria-label="Main" className="hidden gap-8 font-display text-xl font-semibold sm:flex">
          {links}
        </nav>
        <MobileMenu>{links}</MobileMenu>
      </div>
    </header>
  );
}
