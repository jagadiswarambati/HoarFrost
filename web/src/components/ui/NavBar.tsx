"use client";

import Link from "next/link";
import { ThemeToggle } from "./ThemeToggle";

/** Minimal top bar component exported for unit testing and standalone reuse. */
export function NavBar() {
  return (
    <header className="site-topbar">
      <div className="site-topbar-inner">
        <Link href="/" className="wordmark">
          Hoarfrost
        </Link>
        <ThemeToggle />
      </div>
    </header>
  );
}
