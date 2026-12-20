"use client";

import Link from "next/link";
import { useState } from "react";
import { NAV_ITEMS } from "@/lib/navFlags";
import { LangToggle } from "./LangToggle";

export function NavBar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const visibleLinks = NAV_ITEMS.filter((item) => item.enabled);

  return (
    <header className="site-header">
      <div className="site-header-inner">
        <Link href="/" className="brand-link">
          <svg
            className="brand-icon"
            width="24"
            height="24"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 2v20" />
            <path d="m4.93 7 14.14 10" />
            <path d="m19.07 7-14.14 10" />
          </svg>
          <span>Hoarfrost</span>
        </Link>

        <div className="nav-controls">
          <LangToggle />
          <button
            type="button"
            className="menu-toggle"
            aria-expanded={menuOpen}
            aria-controls="primary-nav"
            onClick={() => setMenuOpen((prev) => !prev)}
          >
            {menuOpen ? "Close" : "Menu"}
          </button>
        </div>

        <nav
          id="primary-nav"
          aria-label="Primary"
          className="site-nav"
          data-open={menuOpen ? "true" : "false"}
        >
          {visibleLinks.map((item) => (
            <Link
              key={item.key}
              href={item.href}
              className="nav-link"
              onClick={() => setMenuOpen(false)}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
