"use client";

import { useEffect, useRef, type ReactNode } from "react";

/** A <details> menu, so it opens without JavaScript. The script only closes it. */
export function MobileMenu({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    const menu = ref.current;
    if (!menu) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || !menu.open) return;
      menu.open = false;
      menu.querySelector("summary")?.focus();
    };
    const onClick = (event: MouseEvent) => {
      if (!(event.target instanceof Element)) return;
      if (event.target.closest("a") || !menu.contains(event.target)) menu.open = false;
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("click", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("click", onClick);
    };
  }, []);

  return (
    <details ref={ref} className="relative sm:hidden">
      <summary className="cursor-pointer list-none rounded-full border border-hair px-4 py-1.5 font-medium [&::-webkit-details-marker]:hidden">
        Menu
      </summary>
      <nav
        aria-label="Main menu"
        className="absolute right-0 z-10 mt-2 w-56 rounded-2xl border border-hair bg-surface px-4 py-2 text-lg font-medium shadow-lg"
      >
        {children}
      </nav>
    </details>
  );
}
