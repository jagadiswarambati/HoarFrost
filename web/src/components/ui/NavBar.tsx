"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { NAV_ITEMS } from "@/lib/navFlags";
import { useSavedFarms } from "@/lib/savedFarms";
import { LangToggle } from "./LangToggle";

export function NavBar() {
  const router = useRouter();
  const [menuOpen, setMenuOpen] = useState(false);
  const { farms } = useSavedFarms();
  const visibleLinks = NAV_ITEMS.filter((item) => item.enabled);

  function handleSwitchFarm(value: string) {
    setMenuOpen(false);
    if (value === "__manage__") {
      router.push("/farms/");
    } else if (value) {
      router.push(`/tonight/?hh=${encodeURIComponent(value)}`);
    }
  }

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
          {farms.length > 0 && (
            <label className="farm-switcher-wrap">
              <span className="sr-only">Switch saved farm</span>
              <select
                className="mode-select farm-switcher"
                aria-label="Switch saved farm"
                defaultValue=""
                onChange={(e) => {
                  handleSwitchFarm(e.target.value);
                  e.currentTarget.value = "";
                }}
              >
                <option value="" disabled>
                  Farms ({farms.length})
                </option>
                {farms.map((farm) => (
                  <option key={farm.id} value={farm.id}>
                    {farm.first_name}
                  </option>
                ))}
                <option value="__manage__">Manage my farms…</option>
              </select>
            </label>
          )}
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
